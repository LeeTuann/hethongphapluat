import logging

import httpx

from app.config import Settings
from app.rag.retry import async_call_with_retry
from app.rag.tokenizer import extract_article_refs, normalize_text, tokenize_vietnamese
from app.schemas import RetrievedChunkScore

logger = logging.getLogger(__name__)


class RerankerService:
    """
    Xếp hạng lại ứng viên sau Hybrid Search:
    - jina: Gọi Jina Rerank API (khi có JINA_API_KEY).
    - lexical: Chấm điểm kết hợp term-coverage, bigram overlap, exact Điều/số hiệu match và RRF prior.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.reranker_provider
        if self.provider == "jina" and not settings.jina_api_key:
            logger.warning("Thiếu JINA_API_KEY cho reranker jina, fallback lexical.")
            self.provider = "lexical"

    def _lexical_score(self, query: str, item: RetrievedChunkScore) -> float:
        q_tokens = tokenize_vietnamese(query, drop_stopwords=True)
        d_tokens = tokenize_vietnamese(item.content, drop_stopwords=True)
        if not q_tokens or not d_tokens:
            return 0.0

        q_set = set(q_tokens)
        d_set = set(d_tokens)
        coverage = len(q_set & d_set) / len(q_set)

        # Kiểm tra độ khớp cụm 2 từ liên tiếp (bigram) để tránh trùng từ rời rạc
        q_bigrams = {f"{q_tokens[i]}_{q_tokens[i + 1]}" for i in range(len(q_tokens) - 1)}
        d_bigrams = {f"{d_tokens[i]}_{d_tokens[i + 1]}" for i in range(len(d_tokens) - 1)}
        bigram_overlap = len(q_bigrams & d_bigrams) / len(q_bigrams) if q_bigrams else 0.0

        # Thưởng nếu khớp chính xác mã số điều (ví dụ "Điều 7")
        q_articles = set(extract_article_refs(query))
        d_articles = {item.dieu} if item.dieu else set(extract_article_refs(item.content))
        article_boost = 0.22 if (q_articles and (q_articles & d_articles)) else 0.0

        # Thưởng nếu khớp con số định lượng đặc trưng (0.25, 0.4, 0.3, 168/2024...)
        norm_q = normalize_text(query)
        norm_d = normalize_text(item.content)
        doc_bonus = 0.12 if (item.so_hieu and normalize_text(item.so_hieu) in norm_q) else 0.0

        # Chuẩn hóa điểm vector/bm25 thành tín hiệu phụ nhẹ
        bm25_signal = min(item.bm25_score / 8.0, 1.0)
        vec_signal = max(0.0, min(item.vector_score, 1.0))

        # Chỉ cộng tín hiệu nếu thực sự có khớp từ vựng hoặc mã điều (giảm false positive câu ngoài phạm vi)
        matched_count = len(q_set & d_set)
        raw = (
            0.48 * coverage
            + 0.20 * bigram_overlap
            + 0.14 * bm25_signal
            + 0.08 * vec_signal
            + article_boost
            + doc_bonus
        )
        if not article_boost and not doc_bonus:
            if coverage < 0.14 or (matched_count < 2 and bigram_overlap == 0.0):
                raw *= 0.28
        return round(float(max(0.0, min(raw, 1.0))), 4)

    async def rerank(
        self, query: str, candidates: list[RetrievedChunkScore], top_k: int = 5
    ) -> list[RetrievedChunkScore]:
        if not candidates:
            return []

        if self.provider == "jina" and self.settings.jina_api_key:
            try:
                async def _call_jina() -> dict:
                    async with httpx.AsyncClient(timeout=12.0) as client:
                        resp = await client.post(
                            "https://api.jina.ai/v1/rerank",
                            headers={
                                "Authorization": f"Bearer {self.settings.jina_api_key}",
                                "Content-Type": "application/json",
                            },
                            json={
                                "model": self.settings.jina_rerank_model,
                                "query": query,
                                "top_n": min(top_k, len(candidates)),
                                "documents": [c.content for c in candidates],
                            },
                        )
                        resp.raise_for_status()
                        return resp.json()

                data = await async_call_with_retry(
                    _call_jina,
                    max_retries=self.settings.api_max_retries,
                    base_delay=self.settings.api_retry_base_delay,
                    label="jina.rerank",
                )
                reranked: list[RetrievedChunkScore] = []
                for r in data.get("results", []):
                    idx = int(r["index"])
                    item = candidates[idx].model_copy(
                        update={"rerank_score": round(float(r["relevance_score"]), 4)}
                    )
                    reranked.append(item)
                return reranked
            except Exception as exc:
                logger.warning("Lỗi gọi Jina Rerank API (%s), fallback lexical.", exc)

        scored = [
            c.model_copy(update={"rerank_score": self._lexical_score(query, c)}) for c in candidates
        ]
        scored.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
        return scored[:top_k]
