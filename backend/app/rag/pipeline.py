import asyncio
import hashlib
import json
import logging
import time
from pathlib import Path

from app.config import PROJECT_ROOT, Settings
from app.db.store import MetadataStore
from app.rag.chunker import fixed_size_chunk, legal_structure_chunk
from app.rag.domains import DEFAULT_DOMAIN_ID, normalize_domain_id
from app.rag.embeddings import EmbeddingService
from app.rag.llm import (
    CRAG_QUOTA_REFUSAL_MESSAGE,
    CRAG_UNAVAILABLE_REFUSAL_MESSAGE,
    LLMService,
    REFUSAL_MESSAGE,
    is_ungrounded_llm_answer,
)
from app.rag.parser import extract_text_from_bytes
from app.rag.query_analyzer import QueryAnalyzer, is_out_of_vietnam_legal_scope
from app.rag.reranker import RerankerService
from app.rag.retriever import HybridRetriever
from app.rag.tokenizer import (
    extract_article_refs,
    extract_legal_compounds,
    extract_substantive_tokens,
)
from app.rag.url_importer import fetch_official_legal_url
from app.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    CompareResponse,
    DocumentCreateMeta,
    DocumentImportUrlRequest,
    DocumentInfo,
    RetrievedChunkScore,
    SearchRequest,
    SearchResponse,
    TrangThaiHieuLuc,
)


def _make_doc_id(so_hieu: str, filename: str) -> str:
    seed = f"{so_hieu.strip().lower()}::{filename.strip().lower()}"
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


logger = logging.getLogger(__name__)


_SUPP_CLAUSE_MARKERS: tuple[str, ...] = (
    "hình thức xử phạt bổ sung",
    "biện pháp khắc phục hậu quả",
    "trừ điểm",
    "tước quyền sử dụng",
)


def _strip_chunk_header(content: str) -> str:
    lines = (content or "").splitlines()
    if lines and lines[0].startswith("[") and lines[0].endswith("]"):
        return "\n".join(lines[1:]).strip()
    return (content or "").strip()


def _strip_supp_suffix(body: str) -> str:
    marker = "\n[Quy định bổ sung / trừ điểm liên quan trong cùng Điều]:"
    idx = body.find(marker)
    return body[:idx].strip() if idx != -1 else body.strip()


def _is_standalone_subquery(sq: str) -> bool:
    return bool(
        extract_legal_compounds(sq)
        or extract_article_refs(sq)
        or len(extract_substantive_tokens(sq)) >= 3
    )


class LegalRAGPipeline:
    """Điều phối trọn vẹn 2 luồng Ingestion & Query cho hệ thống Hybrid RAG pháp luật."""

    def __init__(self, settings: Settings, store: MetadataStore) -> None:
        self.settings = settings
        self.store = store
        self.embedder = EmbeddingService(settings)
        self.retriever = HybridRetriever(settings, self.embedder, store=store)
        self.reranker = RerankerService(settings)
        self.query_analyzer = QueryAnalyzer(settings)
        self.llm = LLMService(settings)
        self.reload_index()

    def reload_index(self) -> None:
        all_chunks = self.store.list_chunks()
        self.retriever.sync_all_chunks(all_chunks)

    def ingest_text(
        self,
        filename: str,
        text: str,
        meta: DocumentCreateMeta,
        replace_existing: bool = False,
    ) -> DocumentInfo:
        if not text.strip():
            raise ValueError("Không trích xuất được nội dung văn bản từ tài liệu đầu vào.")

        doc_id = _make_doc_id(meta.so_hieu, filename)
        if replace_existing:
            existing = self.store.find_document_by_so_hieu(meta.so_hieu)
            if existing is not None and existing.doc_id != doc_id:
                self.delete_document(existing.doc_id)

        self.store.upsert_document(doc_id=doc_id, filename=filename, meta=meta)

        structure_chunks = legal_structure_chunk(text, doc_id, meta)
        fixed_chunks = fixed_size_chunk(text, doc_id, meta)
        all_chunks = [*structure_chunks, *fixed_chunks]

        self.store.replace_chunks(doc_id, all_chunks)
        self.retriever.remove_document(doc_id)
        self.retriever.add_chunks(all_chunks)

        info = self.store.get_document(doc_id)
        assert info is not None
        return info

    def ingest_document(
        self,
        filename: str,
        raw_bytes: bytes,
        meta: DocumentCreateMeta,
        replace_existing: bool = False,
    ) -> DocumentInfo:
        text = extract_text_from_bytes(filename, raw_bytes)
        return self.ingest_text(filename, text, meta, replace_existing=replace_existing)

    def import_from_url(self, req: DocumentImportUrlRequest) -> DocumentInfo:
        max_bytes = max(1, self.settings.max_upload_mb) * 1024 * 1024
        fetched = fetch_official_legal_url(req.url, max_bytes=max_bytes)

        so_hieu = req.so_hieu.strip() or fetched.so_hieu.strip()
        ten_van_ban = req.ten_van_ban.strip() or fetched.ten_van_ban.strip()
        if not so_hieu:
            raise ValueError(
                "Không tự động nhận diện được Số hiệu văn bản từ URL. Vui lòng nhập thêm ô Số hiệu."
            )
        if not ten_van_ban:
            raise ValueError(
                "Không tự động nhận diện được Tên văn bản từ URL. Vui lòng nhập thêm ô Tên văn bản."
            )

        meta = DocumentCreateMeta(
            so_hieu=so_hieu,
            ten_van_ban=ten_van_ban,
            loai_van_ban=req.loai_van_ban.strip() or fetched.loai_van_ban or "Nghị định",
            linh_vuc=normalize_domain_id(req.linh_vuc or DEFAULT_DOMAIN_ID),
            ngay_ban_hanh=req.ngay_ban_hanh.strip() or fetched.ngay_ban_hanh,
            ngay_hieu_luc=req.ngay_hieu_luc.strip() or fetched.ngay_hieu_luc,
            trang_thai=req.trang_thai,
            van_ban_thay_the=req.van_ban_thay_the.strip(),
            source_url=fetched.source_url,
        )
        return self.ingest_text(
            filename=fetched.filename,
            text=fetched.text,
            meta=meta,
            replace_existing=req.replace_existing,
        )

    def seed_official_corpus(self, replace_existing: bool = False) -> list[DocumentInfo]:
        """Nạp trọn bộ văn bản pháp luật toàn văn chính thống từ data/raw/corpus/manifest.json."""
        corpus_dir = PROJECT_ROOT / "data" / "raw" / "corpus"
        manifest_path = corpus_dir / "manifest.json"
        if not manifest_path.exists():
            raise ValueError(
                "Chưa tìm thấy data/raw/corpus/manifest.json. "
                "Vui lòng chạy: backend\\.venv\\Scripts\\python.exe backend\\scripts\\fetch_official_corpus.py"
            )

        entries = json.loads(manifest_path.read_text(encoding="utf-8"))
        docs: list[DocumentInfo] = []
        for entry in entries:
            fname = str(entry["filename"])
            fpath = corpus_dir / fname
            if not fpath.exists():
                continue
            so_hieu = str(entry["so_hieu"])
            existing = self.store.find_document_by_so_hieu(so_hieu)
            if existing is not None and not replace_existing:
                docs.append(existing)
                continue
            meta = DocumentCreateMeta(
                so_hieu=so_hieu,
                ten_van_ban=str(entry["ten_van_ban"]),
                loai_van_ban=str(entry.get("loai_van_ban", "Nghị định")),
                linh_vuc=normalize_domain_id(str(entry.get("linh_vuc", DEFAULT_DOMAIN_ID))),
                ngay_ban_hanh=str(entry.get("ngay_ban_hanh", "")),
                ngay_hieu_luc=str(entry.get("ngay_hieu_luc", "")),
                trang_thai=entry.get("trang_thai", "con_hieu_luc"),
                van_ban_thay_the=str(entry.get("van_ban_thay_the", "")),
                source_url=str(entry.get("source_url", "https://congbao.chinhphu.vn")),
            )
            text = fpath.read_text(encoding="utf-8")
            docs.append(self.ingest_text(fname, text, meta, replace_existing=replace_existing))
        return docs

    def seed_sample_documents(self) -> list[DocumentInfo]:
        """Nạp 2 trích đoạn mẫu: NĐ 168/2024 (còn hiệu lực) và NĐ 100/2019 (hết hiệu lực)."""
        raw_dir = PROJECT_ROOT / "data" / "raw"
        samples = [
            (
                "mau_nd_168_2024_gtdb.txt",
                DocumentCreateMeta(
                    so_hieu="168/2024/NĐ-CP",
                    ten_van_ban="[Mẫu kiểm thử] Nghị định 168/2024/NĐ-CP về xử phạt VPHC và trừ điểm GPLX",
                    loai_van_ban="Nghị định",
                    linh_vuc="giao_thong",
                    ngay_ban_hanh="2024-12-26",
                    ngay_hieu_luc="2025-01-01",
                    trang_thai="con_hieu_luc",
                    van_ban_thay_the="",
                    source_url="https://vbpl.vn",
                ),
            ),
            (
                "mau_nd_100_2019_gtdb.txt",
                DocumentCreateMeta(
                    so_hieu="100/2019/NĐ-CP",
                    ten_van_ban="[Mẫu cũ - Hết hiệu lực] Nghị định 100/2019/NĐ-CP về xử phạt VPHC giao thông",
                    loai_van_ban="Nghị định",
                    linh_vuc="giao_thong",
                    ngay_ban_hanh="2019-12-30",
                    ngay_hieu_luc="2020-01-01",
                    trang_thai="het_hieu_luc",
                    van_ban_thay_the="168/2024/NĐ-CP",
                    source_url="https://vbpl.vn",
                ),
            ),
        ]

        docs: list[DocumentInfo] = []
        for fname, meta in samples:
            existing = self.store.find_document_by_so_hieu(meta.so_hieu)
            if existing is not None:
                docs.append(existing)
                continue
            fpath: Path = raw_dir / fname
            if fpath.exists():
                docs.append(self.ingest_document(fname, fpath.read_bytes(), meta))
        return docs

    def update_status(
        self, doc_id: str, trang_thai: TrangThaiHieuLuc, van_ban_thay_the: str = ""
    ) -> DocumentInfo | None:
        doc = self.store.update_document_status(doc_id, trang_thai, van_ban_thay_the)
        if doc is None:
            return None
        self.retriever.update_document_status(doc_id, trang_thai)
        return doc

    def delete_document(self, doc_id: str) -> bool:
        deleted = self.store.delete_document(doc_id)
        if deleted:
            self.retriever.remove_document(doc_id)
        return deleted

    def _expand_parent_excerpt(self, chunk: RetrievedChunkScore) -> str:
        """
        Parent-Child Context Expansion:
        - Tìm kiếm vẫn chạy trên chunk con (Khoản/Điểm) để đạt độ chính xác cao.
        - Khi đưa vào LLM & khung xem nguyên văn, tự mở rộng lên toàn Điều (nếu <= parent_context_max_chars)
          hoặc kèm câu dẫn mở đầu và khoản xử phạt bổ sung / trừ điểm trong cùng Điều.
        """
        if (
            not self.settings.enable_parent_child_expansion
            or not chunk.dieu
            or not chunk.khoan
        ):
            return chunk.content

        if hasattr(self.retriever, "get_article_siblings"):
            siblings = self.retriever.get_article_siblings(chunk.doc_id, chunk.dieu)
        else:
            struct_map = getattr(self.retriever, "_chunks", {}).get("structure", {})
            siblings = sorted(
                (
                    c
                    for c in struct_map.values()
                    if c.doc_id == chunk.doc_id and c.dieu == chunk.dieu
                ),
                key=lambda c: c.chunk_index,
            )
        if len(siblings) <= 1:
            return chunk.content

        max_chars = max(400, self.settings.parent_context_max_chars)
        first_lines = (siblings[0].content or "").splitlines()
        if first_lines and first_lines[0].startswith("[") and first_lines[0].endswith("]"):
            parent_header = first_lines[0].replace(f" - {siblings[0].khoan}", "").strip()
        else:
            parent_header = f"[{chunk.so_hieu} | {chunk.dieu}]"

        # Case A: toàn bộ Điều gọn trong ngân sách parent_context_max_chars -> ghép trọn vẹn theo thứ tự
        full_parts = [
            _strip_supp_suffix(_strip_chunk_header(s.content))
            for s in siblings
            if not s.is_table
        ]
        full_parts = [p for p in full_parts if p]
        full_combined = parent_header + "\n" + "\n".join(full_parts)
        if full_parts and len(full_combined) <= max_chars:
            return full_combined

        # Case B: Điều rất dài -> giữ chunk con + câu dẫn mở đầu + khoản xử phạt bổ sung / trừ điểm
        base = chunk.content.strip()
        extras_before: list[str] = []
        extras_after: list[str] = []
        used_len = len(base)

        for sib in siblings:
            if sib.chunk_id == chunk.chunk_id or sib.is_table:
                continue
            sib_body = _strip_supp_suffix(_strip_chunk_header(sib.content))
            if not sib_body or sib_body in base:
                continue
            if not sib.khoan:
                if used_len + len(sib_body) + 2 <= max_chars:
                    extras_before.append(sib_body)
                    used_len += len(sib_body) + 2
                continue
            low = sib_body.lower()
            if any(marker in low for marker in _SUPP_CLAUSE_MARKERS):
                if used_len + len(sib_body) + 2 <= max_chars:
                    extras_after.append(sib_body)
                    used_len += len(sib_body) + 2

        if not extras_before and not extras_after:
            return base

        parts: list[str] = []
        if extras_before:
            header_line = base.splitlines()[0] if base.startswith("[") else ""
            body_line = _strip_chunk_header(base)
            if header_line:
                parts.append(header_line)
            parts.extend(extras_before)
            parts.append(body_line)
        else:
            parts.append(base)
        parts.extend(extras_after)
        return "\n".join(p for p in parts if p).strip()

    def _to_citations(
        self, chunks: list[RetrievedChunkScore], expand_parent: bool = False
    ) -> list[Citation]:
        return [
            Citation(
                index=idx,
                chunk_id=c.chunk_id,
                so_hieu=c.so_hieu,
                ten_van_ban=c.ten_van_ban,
                linh_vuc=c.linh_vuc,
                dieu=c.dieu,
                khoan=c.khoan,
                trang_thai=c.trang_thai,
                source_url=c.source_url,
                excerpt=self._expand_parent_excerpt(c) if expand_parent else c.content,
                score=c.rerank_score if c.rerank_score > 0 else c.rrf_score,
            )
            for idx, c in enumerate(chunks, start=1)
        ]

    async def _retrieve_and_rerank_hybrid(
        self, query: str, only_effective: bool, top_k: int, linh_vuc: str = ""
    ) -> tuple[bool, list[str], list[RetrievedChunkScore]]:
        is_scenario, sub_queries = self.query_analyzer.analyze(query)

        # Gộp batch embedding trong 1 lượt gọi API duy nhất cho tất cả sub_queries
        batches = await asyncio.to_thread(
            self.retriever.search_batch,
            sub_queries,
            "structure",
            "hybrid",
            only_effective,
            self.settings.top_k_retrieve,
            linh_vuc,
        )

        # Gộp ứng viên & loại trùng lặp theo chunk_id (chỉ nhận điểm sub-query cho ý độc lập đủ ngữ cảnh)
        threshold = self.settings.rerank_confidence_threshold
        candidate_pool: dict[str, RetrievedChunkScore] = {}
        best_sub_scores: dict[str, float] = {}
        sub_top1_ids: set[str] = set()
        sub_compound_matched_ids: set[str] = set()
        for sq, items in zip(sub_queries, batches):
            per_sub_reranked = await self.reranker.rerank(
                sq,
                items,
                top_k=max(3, top_k),
                linh_vuc=linh_vuc,
                context_query=query,
            )
            for item in per_sub_reranked:
                existing = candidate_pool.get(item.chunk_id)
                if existing is None or item.rerank_score > existing.rerank_score:
                    candidate_pool[item.chunk_id] = item

            if _is_standalone_subquery(sq) or len(sub_queries) == 1:
                for item in per_sub_reranked:
                    prev = best_sub_scores.get(item.chunk_id, 0.0)
                    if item.rerank_score > prev:
                        best_sub_scores[item.chunk_id] = item.rerank_score
                if per_sub_reranked:
                    top_item = per_sub_reranked[0]
                    matched_top = (
                        extract_legal_compounds(sq)
                        & extract_legal_compounds(top_item.content)
                    )
                    if top_item.rerank_score >= threshold and (
                        matched_top or top_item.rerank_score >= threshold + 0.06
                    ):
                        sub_top1_ids.add(top_item.chunk_id)
                    if matched_top and top_item.rerank_score >= threshold + 0.18:
                        sub_compound_matched_ids.add(top_item.chunk_id)

        # Chấm điểm trên câu hỏi gốc để cân bằng thứ tự tổng thể
        candidates = list(candidate_pool.values())
        if not candidates:
            return is_scenario, sub_queries, []

        full_scored = await self.reranker.rerank(
            query,
            candidates,
            top_k=len(candidates),
            linh_vuc=linh_vuc,
            context_query=query,
        )

        if not is_scenario or len(sub_queries) <= 1:
            if len(sub_queries) == 1 and sub_queries[0].strip() != query.strip():
                merged_single: list[RetrievedChunkScore] = []
                for chunk in full_scored:
                    f_score = chunk.rerank_score
                    s_score = best_sub_scores.get(chunk.chunk_id, 0.0)
                    eff = (
                        max(f_score, round(0.85 * s_score + 0.15 * f_score, 4))
                        if s_score > 0.0
                        else f_score
                    )
                    merged_single.append(chunk.model_copy(update={"rerank_score": eff}))
                merged_single.sort(key=lambda x: (x.rerank_score, x.rrf_score), reverse=True)
                return is_scenario, sub_queries, merged_single[:top_k]
            return is_scenario, sub_queries, full_scored[:top_k]

        # Với tình huống đa ý định, kết hợp điểm câu hỏi gốc với điểm sub-query độc lập
        # để một mệnh đề phụ ngắn không tự vượt ngưỡng khi câu hỏi gốc hoàn toàn lệch chủ đề,
        # nhưng vẫn giữ lại top-1 khớp thuật ngữ mạnh trong tình huống dài 4-5 hành vi.
        adjusted_by_id: dict[str, RetrievedChunkScore] = {}
        for chunk in full_scored:
            f_score = chunk.rerank_score
            s_score = best_sub_scores.get(chunk.chunk_id, 0.0)
            if s_score >= threshold and (
                f_score >= 0.08 or chunk.chunk_id in sub_compound_matched_ids
            ):
                eff = max(f_score, round(0.8 * s_score + 0.2 * f_score, 4))
            else:
                eff = f_score
            adjusted_by_id[chunk.chunk_id] = chunk.model_copy(update={"rerank_score": eff})

        limit = max(top_k, len(sub_queries))
        ordered_all = sorted(
            adjusted_by_id.values(),
            key=lambda x: (x.rerank_score, x.rrf_score),
            reverse=True,
        )
        reserved = sorted(
            (
                adjusted_by_id[cid]
                for cid in sub_top1_ids
                if cid in adjusted_by_id and adjusted_by_id[cid].rerank_score >= threshold
            ),
            key=lambda x: (x.rerank_score, x.rrf_score),
            reverse=True,
        )[:limit]
        selected: dict[str, RetrievedChunkScore] = {c.chunk_id: c for c in reserved}
        per_article_count: dict[tuple[str, str], int] = {}
        for c in reserved:
            if c.dieu:
                key = (c.doc_id, c.dieu)
                per_article_count[key] = per_article_count.get(key, 0) + 1

        # Pass 1: ưu tiên đa dạng Điều (giới hạn tối đa 2 khoản/Điều để tránh 1 Điều chiếm hết slot)
        for cand in ordered_all:
            if len(selected) >= limit:
                break
            if cand.chunk_id in selected:
                continue
            if cand.dieu:
                key = (cand.doc_id, cand.dieu)
                if per_article_count.get(key, 0) >= 2:
                    continue
                per_article_count[key] = per_article_count.get(key, 0) + 1
            selected[cand.chunk_id] = cand

        # Pass 2: bù thêm nếu chưa đủ limit
        if len(selected) < limit:
            for cand in ordered_all:
                if len(selected) >= limit:
                    break
                if cand.chunk_id not in selected:
                    selected[cand.chunk_id] = cand

        ordered = sorted(
            selected.values(),
            key=lambda x: (x.rerank_score, x.rrf_score),
            reverse=True,
        )
        return is_scenario, sub_queries, ordered

    async def _run_crag_with_timeout(self, query: str) -> tuple[bool, str]:
        timeout_sec = max(5.0, float(self.settings.crag_timeout_seconds)) + 2.0
        try:
            used_crag, crag_text = await asyncio.wait_for(
                asyncio.to_thread(self.llm.generate_crag_answer, query),
                timeout=timeout_sec,
            )
        except asyncio.TimeoutError:
            logger.warning(
                "CRAG vượt quá giới hạn chờ %.1fs, trả về thông báo từ chối an toàn.",
                timeout_sec,
            )
            return False, CRAG_UNAVAILABLE_REFUSAL_MESSAGE
        if used_crag:
            return True, crag_text
        reason = getattr(self.llm, "last_crag_error", "")
        if reason == "quota":
            return False, CRAG_QUOTA_REFUSAL_MESSAGE
        if reason in ("timeout", "unavailable"):
            return False, CRAG_UNAVAILABLE_REFUSAL_MESSAGE
        return False, crag_text

    async def answer(self, request: ChatRequest, log: bool = True) -> ChatResponse:
        start = time.perf_counter()
        top_k = request.top_k if request.top_k is not None else self.settings.top_k_final
        enable_crag = (
            request.enable_crag
            if request.enable_crag is not None
            else self.settings.enable_crag_default
        )

        if request.mode == "naive":
            # Baseline Naive RAG: fixed-size chunking + Vector Search thuần, không tách ý, không reranker
            chunks = await asyncio.to_thread(
                self.retriever.search,
                request.query,
                "fixed",
                "vector",
                request.only_effective,
                top_k,
                request.linh_vuc,
            )
            citations = self._to_citations(chunks, expand_parent=False)
            answer_text, used_provider = await asyncio.to_thread(
                self.llm.generate_answer_with_meta, request.query, citations, [request.query]
            )
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            resp = ChatResponse(
                answer=answer_text,
                mode="naive",
                refused=False,
                used_crag=False,
                is_scenario=False,
                sub_queries=[request.query],
                citations=citations,
                retrieved_chunks=chunks,
                latency_ms=latency_ms,
                llm_provider=used_provider,
            )
            if log:
                await asyncio.to_thread(
                    self.store.log_chat,
                    request.query,
                    "naive",
                    False,
                    False,
                    [request.query],
                    answer_text,
                    latency_ms,
                )
            return resp

        if is_out_of_vietnam_legal_scope(request.query):
            used_crag = False
            answer_text = REFUSAL_MESSAGE
            if enable_crag:
                used_crag, crag_text = await self._run_crag_with_timeout(request.query)
                answer_text = crag_text

            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            resp = ChatResponse(
                answer=answer_text,
                mode="hybrid",
                refused=not used_crag,
                used_crag=used_crag,
                is_scenario=False,
                sub_queries=[request.query],
                citations=[],
                retrieved_chunks=[],
                latency_ms=latency_ms,
                llm_provider=self.llm.provider,
            )
            if log:
                await asyncio.to_thread(
                    self.store.log_chat,
                    request.query,
                    "hybrid",
                    not used_crag,
                    used_crag,
                    [request.query],
                    answer_text,
                    latency_ms,
                )
            return resp

        is_scenario, sub_queries, chunks = await self._retrieve_and_rerank_hybrid(
            request.query, request.only_effective, top_k, request.linh_vuc
        )
        best_score = max((c.rerank_score for c in chunks), default=0.0)
        threshold = self.settings.rerank_confidence_threshold

        # Kiểm tra ngưỡng tin cậy chống ảo giác
        if not chunks or best_score < threshold:
            used_crag = False
            answer_text = REFUSAL_MESSAGE
            if enable_crag:
                used_crag, crag_text = await self._run_crag_with_timeout(request.query)
                answer_text = crag_text

            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            resp = ChatResponse(
                answer=answer_text,
                mode="hybrid",
                refused=not used_crag,
                used_crag=used_crag,
                is_scenario=is_scenario,
                sub_queries=sub_queries,
                citations=[],
                retrieved_chunks=chunks,
                latency_ms=latency_ms,
                llm_provider=self.llm.provider,
            )
            if log:
                await asyncio.to_thread(
                    self.store.log_chat,
                    request.query,
                    "hybrid",
                    not used_crag,
                    used_crag,
                    sub_queries,
                    answer_text,
                    latency_ms,
                )
            return resp

        # Lọc các đoạn đủ ngưỡng tin cậy (giữ ít nhất top-1 đã qua ngưỡng)
        kept = [c for c in chunks if c.rerank_score >= threshold * 0.78] or chunks[:1]
        citations = self._to_citations(kept, expand_parent=True)
        answer_text, used_provider = await asyncio.to_thread(
            self.llm.generate_answer_with_meta, request.query, citations, sub_queries
        )

        # Đồng bộ trạng thái từ chối nếu chính LLM kết luận toàn bộ căn cứ không liên quan câu hỏi
        ungrounded, cleaned_text = is_ungrounded_llm_answer(answer_text)
        if not ungrounded:
            answer_text = cleaned_text
        else:
            refusal_tail = REFUSAL_MESSAGE
            if enable_crag:
                used_crag, crag_text = await self._run_crag_with_timeout(request.query)
                if used_crag:
                    latency_ms = round((time.perf_counter() - start) * 1000, 2)
                    resp = ChatResponse(
                        answer=crag_text,
                        mode="hybrid",
                        refused=False,
                        used_crag=True,
                        is_scenario=is_scenario,
                        sub_queries=sub_queries,
                        citations=[],
                        retrieved_chunks=kept,
                        latency_ms=latency_ms,
                        llm_provider=used_provider,
                    )
                    if log:
                        await asyncio.to_thread(
                            self.store.log_chat,
                            request.query,
                            "hybrid",
                            False,
                            True,
                            sub_queries,
                            crag_text,
                            latency_ms,
                        )
                    return resp
                refusal_tail = crag_text or REFUSAL_MESSAGE

            refusal_text = f"{cleaned_text}\n\n{refusal_tail}" if cleaned_text else refusal_tail
            latency_ms = round((time.perf_counter() - start) * 1000, 2)
            resp = ChatResponse(
                answer=refusal_text,
                mode="hybrid",
                refused=True,
                used_crag=False,
                is_scenario=is_scenario,
                sub_queries=sub_queries,
                citations=[],
                retrieved_chunks=kept,
                latency_ms=latency_ms,
                llm_provider=used_provider,
            )
            if log:
                await asyncio.to_thread(
                    self.store.log_chat,
                    request.query,
                    "hybrid",
                    True,
                    False,
                    sub_queries,
                    refusal_text,
                    latency_ms,
                )
            return resp

        latency_ms = round((time.perf_counter() - start) * 1000, 2)

        resp = ChatResponse(
            answer=answer_text,
            mode="hybrid",
            refused=False,
            used_crag=False,
            is_scenario=is_scenario,
            sub_queries=sub_queries,
            citations=citations,
            retrieved_chunks=kept,
            latency_ms=latency_ms,
            llm_provider=used_provider,
        )
        if log:
            await asyncio.to_thread(
                self.store.log_chat,
                request.query,
                "hybrid",
                False,
                False,
                sub_queries,
                answer_text,
                latency_ms,
            )
        return resp

    async def search(self, request: SearchRequest) -> SearchResponse:
        """Tra cứu điều khoản thuần Hybrid Retrieval + Rerank, không gọi LLM và không ghi chat_logs."""
        start = time.perf_counter()
        if is_out_of_vietnam_legal_scope(request.query):
            return SearchResponse(
                query=request.query,
                total=0,
                citations=[],
                latency_ms=round((time.perf_counter() - start) * 1000, 2),
            )
        doc_type_filter = request.loai_van_ban.strip().lower()
        fetch_k = min(24, max(request.top_k * 3, 12)) if doc_type_filter else request.top_k
        _, _, chunks = await self._retrieve_and_rerank_hybrid(
            request.query, request.only_effective, fetch_k, request.linh_vuc
        )
        filtered = [c for c in chunks if c.rerank_score >= 0.08]
        if doc_type_filter:
            docs = await asyncio.to_thread(self.store.list_documents, request.linh_vuc or None)
            allowed_doc_ids = {
                d.doc_id for d in docs if d.loai_van_ban.strip().lower() == doc_type_filter
            }
            filtered = [c for c in filtered if c.doc_id in allowed_doc_ids]
        filtered = filtered[: request.top_k]
        citations = self._to_citations(filtered, expand_parent=True)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        return SearchResponse(
            query=request.query,
            total=len(citations),
            citations=citations,
            latency_ms=latency_ms,
        )

    async def compare(
        self, query: str, only_effective: bool = True, top_k: int = 5, linh_vuc: str = ""
    ) -> CompareResponse:
        naive_req = ChatRequest(
            query=query, mode="naive", linh_vuc=linh_vuc, only_effective=only_effective, top_k=top_k
        )
        hybrid_req = ChatRequest(
            query=query, mode="hybrid", linh_vuc=linh_vuc, only_effective=only_effective, top_k=top_k
        )
        naive_resp, hybrid_resp = await asyncio.gather(
            self.answer(naive_req, log=False),
            self.answer(hybrid_req, log=False),
        )
        return CompareResponse(query=query, naive=naive_resp, hybrid=hybrid_resp)
