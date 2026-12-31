import asyncio
import logging
import math

import httpx

from app.config import Settings
from app.rag.retry import async_call_with_retry
from app.rag.tokenizer import (
    GENERIC_LEGAL_SYLLABLES,
    extract_article_refs,
    extract_legal_compounds,
    extract_substantive_tokens,
    normalize_text,
    tokenize_vietnamese,
)
from app.schemas import RetrievedChunkScore

logger = logging.getLogger(__name__)


def _sigmoid(score: float) -> float:
    clamped = max(-20.0, min(20.0, float(score)))
    return 1.0 / (1.0 + math.exp(-clamped))


_CRIMINAL_NOISE_PENALTY = 0.70

_ADMIN_PENALTY_HINTS: tuple[str, ...] = (
    "xử phạt hành chính",
    "vi phạm hành chính",
    "phạt hành chính",
    "bị phạt sao",
    "phạt bao nhiêu",
    "mức phạt",
    "trừ điểm",
    "giữ xe",
    "tạm giữ phương tiện",
    "tước bằng",
    "tước giấy phép",
    "vượt đèn đỏ",
    "vượt đèn vàng",
    "quên bằng lái",
    "quên mang bằng lái",
    "không đội mũ bảo hiểm",
    "đi ngược chiều",
    "lấn làn",
    "quá tốc độ",
    "nồng độ cồn",
    "không xi nhan",
    "kẹp 3",
)

_CRIMINAL_INTENT_HINTS: tuple[str, ...] = (
    "hình sự",
    "bộ luật hình sự",
    "phạm tội",
    "tội ",
    "tội danh",
    "đi tù",
    "ở tù",
    "phạt tù",
    "án treo",
    "cải tạo không giam giữ",
    "truy cứu",
    "khởi tố",
    "tai nạn",
    "chết người",
    "tử vong",
    "thương tích",
    "tổn hại sức khỏe",
    "chiếm đoạt",
    "lừa đảo",
    "trộm cắp",
    "cướp",
    "đánh người",
    "cố ý gây",
    "giết người",
    "ma túy",
    "tham ô",
    "hối lộ",
    "hậu quả nghiêm trọng",
)


def _should_penalize_criminal_noise(
    query: str, linh_vuc: str = "", context_query: str = ""
) -> bool:
    if linh_vuc == "hinh_su":
        return False
    combined = f" {normalize_text(query)} {normalize_text(context_query)} "
    if any(h in combined for h in _CRIMINAL_INTENT_HINTS):
        return False
    return any(h in combined for h in _ADMIN_PENALTY_HINTS)


def _apply_criminal_noise_penalty(
    items: list[RetrievedChunkScore], penalize: bool
) -> list[RetrievedChunkScore]:
    if not penalize:
        return items
    adjusted = [
        item.model_copy(
            update={"rerank_score": round(item.rerank_score * _CRIMINAL_NOISE_PENALTY, 4)}
        )
        if item.linh_vuc == "hinh_su"
        else item
        for item in items
    ]
    adjusted.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
    return adjusted


_VEHICLE_MISMATCH_PENALTY = 0.80

_VEHICLE_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("moto", ("xe máy", "xe mô tô", "mô tô", "xe gắn máy", "xe tay ga")),
    ("oto", ("xe ô tô", "ô tô", "xe hơi", "xe tải", "xe khách")),
    ("dap", ("xe đạp", "xe đạp máy", "xe thô sơ")),
)


def _detect_exclusive_vehicle(query: str, context_query: str = "") -> str:
    combined = f" {normalize_text(query)} {normalize_text(context_query)} "
    matched = [
        group_id
        for group_id, markers in _VEHICLE_GROUPS
        if any(m in combined for m in markers)
    ]
    return matched[0] if len(matched) == 1 else ""


def _apply_vehicle_mismatch_penalty(
    items: list[RetrievedChunkScore], exclusive_vehicle: str
) -> list[RetrievedChunkScore]:
    if not exclusive_vehicle:
        return items
    own_markers: tuple[str, ...] = ()
    other_markers: list[str] = []
    for group_id, markers in _VEHICLE_GROUPS:
        if group_id == exclusive_vehicle:
            own_markers = markers
        else:
            other_markers.extend(markers)

    adjusted: list[RetrievedChunkScore] = []
    for item in items:
        if item.linh_vuc == "giao_thong":
            first_line = (item.content or "").splitlines()[0] if item.content else ""
            scope_text = (
                first_line if first_line.startswith("[") and first_line.endswith("]") else item.content
            )
            norm_s = normalize_text(scope_text)
            has_other = any(m in norm_s for m in other_markers)
            has_own = any(m in norm_s for m in own_markers)
            if has_other and not has_own:
                adjusted.append(
                    item.model_copy(
                        update={"rerank_score": round(item.rerank_score * _VEHICLE_MISMATCH_PENALTY, 4)}
                    )
                )
                continue
        adjusted.append(item)
    adjusted.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
    return adjusted


class RerankerService:
    """
    Xếp hạng lại ứng viên sau Hybrid Search:
    - jina: Gọi Jina Rerank API (khi có JINA_API_KEY).
    - cohere: Gọi Cohere Rerank API v2 (khi có COHERE_API_KEY).
    - local_onnx: Cross-Encoder ONNX chạy local bằng fastembed (0 đồng, không cần GPU rời).
    - lexical: Chấm điểm kết hợp term-coverage, bigram overlap, exact Điều/số hiệu match và RRF prior.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.provider = settings.reranker_provider
        self._onnx_reranker = None
        if self.provider == "jina" and not settings.jina_api_key:
            logger.warning("Thiếu JINA_API_KEY cho reranker jina, fallback lexical.")
            self.provider = "lexical"
        elif self.provider == "cohere" and not settings.cohere_api_key:
            logger.warning("Thiếu COHERE_API_KEY cho reranker cohere, fallback lexical.")
            self.provider = "lexical"

    def _load_onnx_reranker(self):
        if self._onnx_reranker is None:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._onnx_reranker = TextCrossEncoder(
                model_name=self.settings.local_reranker_model
            )
        return self._onnx_reranker

    def _score_local_onnx(self, query: str, documents: list[str]) -> list[float]:
        reranker = self._load_onnx_reranker()
        raw_scores = [float(s) for s in reranker.rerank(query, documents)]
        if any(s < 0.0 or s > 1.0 for s in raw_scores):
            return [_sigmoid(s) for s in raw_scores]
        return raw_scores

    def _lexical_score(
        self, query: str, item: RetrievedChunkScore, bm25_denom: float = 8.0
    ) -> float:
        q_tokens = tokenize_vietnamese(query, drop_stopwords=True)
        d_tokens = tokenize_vietnamese(item.content, drop_stopwords=True)
        if not q_tokens or not d_tokens:
            return 0.0

        q_set = set(q_tokens)
        d_set = set(d_tokens)
        q_sub = extract_substantive_tokens(query)
        sub_matches = q_sub & d_set
        coverage = (
            (len(sub_matches) / len(q_sub))
            if q_sub
            else (len(q_set & d_set) / len(q_set))
        )

        # Kiểm tra độ khớp cụm 2 từ liên tiếp (bigram) để tránh trùng từ rời rạc,
        # bỏ qua các cặp thuần từ hành chính chung chung (căn_cứ, quy_định, tổ_chức...)
        q_bigrams = {
            f"{q_tokens[i]}_{q_tokens[i + 1]}"
            for i in range(len(q_tokens) - 1)
            if not (
                q_tokens[i] in GENERIC_LEGAL_SYLLABLES
                and q_tokens[i + 1] in GENERIC_LEGAL_SYLLABLES
            )
        }
        d_bigrams = {f"{d_tokens[i]}_{d_tokens[i + 1]}" for i in range(len(d_tokens) - 1)}
        bigram_overlap = len(q_bigrams & d_bigrams) / len(q_bigrams) if q_bigrams else 0.0

        # Kiểm tra độ khớp thuật ngữ pháp lý chuyên ngành (cụm từ ghép)
        q_compounds = extract_legal_compounds(query)
        d_compounds = extract_legal_compounds(item.content)
        matched_compounds = q_compounds & d_compounds
        compound_bonus = (
            (0.06 + 0.08 * (len(matched_compounds) / len(q_compounds)))
            if (matched_compounds and q_compounds)
            else 0.0
        )

        # Thưởng nếu khớp chính xác mã số điều (ví dụ "Điều 7")
        q_articles = set(extract_article_refs(query))
        d_articles = {item.dieu} if item.dieu else set(extract_article_refs(item.content))
        article_boost = 0.22 if (q_articles and (q_articles & d_articles)) else 0.0

        # Thưởng nếu khớp con số định lượng đặc trưng (0.25, 0.4, 0.3, 168/2024...)
        norm_q = normalize_text(query)
        doc_bonus = 0.12 if (item.so_hieu and normalize_text(item.so_hieu) in norm_q) else 0.0

        # Chuẩn hóa điểm vector/bm25 thành tín hiệu phụ nhẹ theo max của batch (tránh bão hòa trên kho lớn)
        denom = max(8.0, float(bm25_denom))
        bm25_signal = min(max(item.bm25_score, 0.0) / denom, 1.0)
        vec_signal = max(0.0, min(item.vector_score, 1.0))

        # Chỉ cộng tín hiệu nếu thực sự có khớp từ vựng chuyên biệt hoặc mã điều (giảm false positive câu ngoài phạm vi)
        raw = (
            0.48 * coverage
            + 0.20 * bigram_overlap
            + 0.14 * bm25_signal
            + 0.08 * vec_signal
            + compound_bonus
            + article_boost
            + doc_bonus
        )
        if not article_boost and not doc_bonus:
            if q_sub and len(sub_matches) == 0:
                raw *= 0.12
            elif q_compounds and not matched_compounds and coverage < 0.25:
                raw *= 0.22
            elif (
                not matched_compounds
                and bigram_overlap < 0.15
                and vec_signal < 0.62
            ):
                raw *= 0.32
            elif coverage < 0.16 or (
                len(sub_matches) < 2 and bigram_overlap == 0.0 and not matched_compounds
            ):
                raw *= 0.28
        return round(float(max(0.0, min(raw, 1.0))), 4)

    async def rerank(
        self,
        query: str,
        candidates: list[RetrievedChunkScore],
        top_k: int = 5,
        *,
        linh_vuc: str = "",
        context_query: str = "",
    ) -> list[RetrievedChunkScore]:
        if not candidates:
            return []

        penalize_criminal = _should_penalize_criminal_noise(
            query, linh_vuc=linh_vuc, context_query=context_query
        )
        exclusive_vehicle = _detect_exclusive_vehicle(query, context_query)
        has_post_adjust = penalize_criminal or bool(exclusive_vehicle)
        req_top_n = len(candidates) if has_post_adjust else min(top_k, len(candidates))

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
                                "top_n": req_top_n,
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
                reranked = _apply_criminal_noise_penalty(reranked, penalize_criminal)
                reranked = _apply_vehicle_mismatch_penalty(reranked, exclusive_vehicle)
                return reranked[:top_k]
            except Exception as exc:
                logger.warning("Lỗi gọi Jina Rerank API (%s), fallback lexical.", exc)

        if self.provider == "cohere" and self.settings.cohere_api_key:
            try:
                async def _call_cohere() -> dict:
                    async with httpx.AsyncClient(timeout=12.0) as client:
                        resp = await client.post(
                            "https://api.cohere.com/v2/rerank",
                            headers={
                                "Authorization": f"Bearer {self.settings.cohere_api_key}",
                                "Content-Type": "application/json",
                            },
                            json={
                                "model": self.settings.cohere_rerank_model,
                                "query": query,
                                "documents": [c.content for c in candidates],
                                "top_n": req_top_n,
                            },
                        )
                        resp.raise_for_status()
                        return resp.json()

                data = await async_call_with_retry(
                    _call_cohere,
                    max_retries=self.settings.api_max_retries,
                    base_delay=self.settings.api_retry_base_delay,
                    label="cohere.rerank",
                )
                reranked = []
                for r in data.get("results", []):
                    idx = int(r["index"])
                    reranked.append(
                        candidates[idx].model_copy(
                            update={"rerank_score": round(float(r["relevance_score"]), 4)}
                        )
                    )
                reranked.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
                reranked = _apply_criminal_noise_penalty(reranked, penalize_criminal)
                reranked = _apply_vehicle_mismatch_penalty(reranked, exclusive_vehicle)
                return reranked[:top_k]
            except Exception as exc:
                logger.warning("Lỗi gọi Cohere Rerank API (%s), fallback lexical.", exc)

        if self.provider == "local_onnx":
            try:
                scores = await asyncio.to_thread(
                    self._score_local_onnx, query, [c.content for c in candidates]
                )
                if len(scores) == len(candidates):
                    scored = [
                        c.model_copy(update={"rerank_score": round(float(s), 4)})
                        for c, s in zip(candidates, scores)
                    ]
                    scored.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
                    scored = _apply_criminal_noise_penalty(scored, penalize_criminal)
                    scored = _apply_vehicle_mismatch_penalty(scored, exclusive_vehicle)
                    return scored[:top_k]
            except Exception as exc:
                logger.warning("Lỗi chạy local ONNX reranker (%s), fallback lexical.", exc)

        bm25_denom = max(8.0, max((c.bm25_score for c in candidates), default=0.0))
        scored = [
            c.model_copy(
                update={"rerank_score": self._lexical_score(query, c, bm25_denom=bm25_denom)}
            )
            for c in candidates
        ]
        scored.sort(key=lambda item: (item.rerank_score, item.rrf_score), reverse=True)
        scored = _apply_criminal_noise_penalty(scored, penalize_criminal)
        scored = _apply_vehicle_mismatch_penalty(scored, exclusive_vehicle)
        return scored[:top_k]
