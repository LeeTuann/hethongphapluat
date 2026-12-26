import hashlib
import logging

import numpy as np

from app.config import Settings
from app.rag.retry import call_with_retry
from app.rag.tokenizer import normalize_text, tokenize_vietnamese

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Hỗ trợ 2 provider:
    - local_hash: Embedding deterministic nhẹ (token + character n-gram L2-normalized), chạy không cần API/GPU.
    - gemini: Google Gemini Embedding API (SDK google-genai hiện hành) có retry/backoff chống lỗi 429.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.embedding_provider
        self.dim = settings.embedding_dim
        self._client = None

        if self.provider == "gemini" and settings.gemini_api_key:
            try:
                from google import genai

                self._client = genai.Client(api_key=settings.gemini_api_key)
            except Exception as exc:
                logger.warning("Không khởi tạo được Gemini Embedding client (%s), fallback local_hash.", exc)
                self.provider = "local_hash"
        elif self.provider == "gemini":
            logger.warning("Thiếu GEMINI_API_KEY cho embedding gemini, fallback local_hash.")
            self.provider = "local_hash"

    @property
    def model_key(self) -> str:
        if self.provider == "gemini":
            return f"gemini:{self.settings.embedding_model}:{self.dim}"
        return f"local_hash:{self.dim}"

    def _local_hash_embed(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        norm = normalize_text(text)
        tokens = tokenize_vietnamese(norm, drop_stopwords=True)

        features: list[tuple[str, float]] = [(f"t:{tok}", 2.0) for tok in tokens]
        for i in range(len(tokens) - 1):
            features.append((f"bi:{tokens[i]}_{tokens[i + 1]}", 1.5))

        # Character 4-grams giúp bắt biến thể chính tả/cách viết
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

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        if self.provider == "gemini" and self._client is not None:
            from google.genai import types

            vectors: list[list[float]] = []
            batch_size = 100
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                response = call_with_retry(
                    lambda b=batch: self._client.models.embed_content(
                        model=self.settings.embedding_model,
                        contents=b,
                        config=types.EmbedContentConfig(output_dimensionality=self.dim),
                    ),
                    max_retries=self.settings.api_max_retries,
                    base_delay=self.settings.api_retry_base_delay,
                    label="gemini.embed_content",
                )
                for emb in response.embeddings:
                    arr = np.asarray(emb.values, dtype=np.float32)
                    norm = float(np.linalg.norm(arr))
                    if norm > 0:
                        arr /= norm
                    vectors.append(arr.tolist())
            return vectors

        return [self._local_hash_embed(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]
