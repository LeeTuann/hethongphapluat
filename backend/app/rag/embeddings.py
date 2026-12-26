import hashlib
import logging
import time

import numpy as np

from app.config import Settings
from app.rag.retry import call_with_retry
from app.rag.tokenizer import normalize_text, tokenize_vietnamese

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Hỗ trợ 3 provider:
    - local_hash: Embedding deterministic siêu nhẹ (token + bigram + char n-gram), chạy tức thì không tải model.
    - local_onnx: Embedding đa ngữ/tiếng Việt THẬT chạy local bằng fastembed + ONNX (0 đồng, không tốn quota API).
    - gemini: Google Gemini Embedding API (SDK google-genai) hỗ trợ xoay vòng nhiều key & retry chống 429.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.embedding_provider
        self.dim = settings.embedding_dim
        self._onnx_model = None
        self._clients: list = []
        self._active_key_idx = 0

        if self.provider == "local_onnx":
            try:
                from fastembed import TextEmbedding

                self._onnx_model = TextEmbedding(model_name=settings.local_embedding_model)
                detected_dim = self._detect_fastembed_dim(settings.local_embedding_model)
                if detected_dim:
                    self.dim = detected_dim
                else:
                    probe = next(iter(self._onnx_model.embed(["kiểm tra"])))
                    self.dim = int(np.asarray(probe).shape[0])
                logger.info(
                    "Khởi tạo Embedding local_onnx thành công: %s (dim=%d).",
                    settings.local_embedding_model,
                    self.dim,
                )
            except Exception as exc:
                logger.warning(
                    "Không khởi tạo được local_onnx (%s), fallback local_hash.",
                    exc,
                )
                self.provider = "local_hash"
                self.dim = settings.embedding_dim

        elif self.provider == "gemini":
            api_keys = settings.get_gemini_api_keys()
            if api_keys:
                try:
                    from google import genai

                    self._clients = [genai.Client(api_key=key) for key in api_keys]
                except Exception as exc:
                    logger.warning(
                        "Không khởi tạo được Gemini Embedding client (%s), fallback local_hash.",
                        exc,
                    )
                    self.provider = "local_hash"
            else:
                logger.warning("Thiếu GEMINI_API_KEY cho embedding gemini, fallback local_hash.")
                self.provider = "local_hash"

    @staticmethod
    def _detect_fastembed_dim(model_name: str) -> int | None:
        try:
            from fastembed import TextEmbedding

            for info in TextEmbedding.list_supported_models():
                if info.get("model", "").lower() == model_name.strip().lower():
                    dim = info.get("dim")
                    if isinstance(dim, int) and dim > 0:
                        return dim
        except Exception:
            pass
        return None

    @property
    def model_key(self) -> str:
        if self.provider == "gemini":
            return f"gemini:{self.settings.embedding_model}:{self.dim}"
        if self.provider == "local_onnx":
            return f"local_onnx:{self.settings.local_embedding_model}:{self.dim}"
        return f"local_hash:{self.dim}"

    def _local_hash_embed(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        norm = normalize_text(text)
        tokens = tokenize_vietnamese(norm, drop_stopwords=True)

        features: list[tuple[str, float]] = [(f"t:{tok}", 2.0) for tok in tokens]
        for i in range(len(tokens) - 1):
            features.append((f"bi:{tokens[i]}_{tokens[i + 1]}", 1.5))

        compact = norm.replace(" ", "_")
        for i in range(max(0, len(compact) - 3)):
            features.append((f"c4:{compact[i : i + 4]}", 0.35))

        if not features:
            return vec.tolist()

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            raw = int.from_bytes(digest, "little")
            idx = raw % self.dim
            sign = 1.0 if ((raw >> 63) & 1) == 0 else -1.0
            vec[idx] += sign * weight

        length = float(np.linalg.norm(vec))
        if length > 0:
            vec /= length
        return vec.tolist()

    def _embed_onnx_batch(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        assert self._onnx_model is not None
        for emb in self._onnx_model.embed(texts):
            arr = np.asarray(emb, dtype=np.float32)
            norm = float(np.linalg.norm(arr))
            if norm > 0:
                arr /= norm
            vectors.append(arr.tolist())
        return vectors

    def _embed_gemini_batch(self, batch: list[str]) -> list[list[float]]:
        from google.genai import types

        n_clients = len(self._clients)
        retries_per_key = 1 if n_clients > 1 else self.settings.api_max_retries
        last_exc: Exception | None = None

        for offset in range(n_clients):
            idx = (self._active_key_idx + offset) % n_clients
            client = self._clients[idx]
            try:
                response = call_with_retry(
                    lambda c=client, b=batch: c.models.embed_content(
                        model=self.settings.embedding_model,
                        contents=b,
                        config=types.EmbedContentConfig(output_dimensionality=self.dim),
                    ),
                    max_retries=retries_per_key,
                    base_delay=self.settings.api_retry_base_delay,
                    label=f"gemini.embed_content[key#{idx + 1}]",
                )
                self._active_key_idx = idx
                vectors: list[list[float]] = []
                for emb in response.embeddings:
                    arr = np.asarray(emb.values, dtype=np.float32)
                    norm = float(np.linalg.norm(arr))
                    if norm > 0:
                        arr /= norm
                    vectors.append(arr.tolist())
                return vectors
            except Exception as exc:
                last_exc = exc
                logger.warning(
                    "Gemini Embedding key #%d lỗi (%s), thử key kế tiếp.",
                    idx + 1,
                    exc,
                )

        assert last_exc is not None
        raise last_exc

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        if self.provider == "local_onnx" and self._onnx_model is not None:
            return self._embed_onnx_batch(texts)

        if self.provider == "gemini" and self._clients:
            vectors: list[list[float]] = []
            batch_size = 100
            for start in range(0, len(texts), batch_size):
                if start > 0 and self.settings.embedding_batch_delay > 0:
                    time.sleep(self.settings.embedding_batch_delay)
                batch = texts[start : start + batch_size]
                vectors.extend(self._embed_gemini_batch(batch))
            return vectors

        return [self._local_hash_embed(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]
