import asyncio
import hashlib
import json
import time
from pathlib import Path

from app.config import PROJECT_ROOT, Settings
from app.db.store import MetadataStore
from app.rag.chunker import fixed_size_chunk, legal_structure_chunk
from app.rag.domains import DEFAULT_DOMAIN_ID, normalize_domain_id
from app.rag.embeddings import EmbeddingService
from app.rag.llm import LLMService, REFUSAL_MESSAGE
from app.rag.parser import extract_text_from_bytes
from app.rag.query_analyzer import QueryAnalyzer
from app.rag.reranker import RerankerService
from app.rag.retriever import HybridRetriever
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
    TrangThaiHieuLuc,
)


def _make_doc_id(so_hieu: str, filename: str) -> str:
    seed = f"{so_hieu.strip().lower()}::{filename.strip().lower()}"
    return hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12]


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

    def seed_official_corpus(self) -> list[DocumentInfo]:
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
            meta = DocumentCreateMeta(
                so_hieu=str(entry["so_hieu"]),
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
            docs.append(self.ingest_text(fname, text, meta, replace_existing=True))
        return docs

    def seed_sample_documents(self) -> list[DocumentInfo]:
        """Nạp 2 trích đoạn mẫu: NĐ 168/2024 (còn hiệu lực) và NĐ 100/2019 (hết hiệu lực)."""
        raw_dir = PROJECT_ROOT / "data" / "raw"
        samples = [
            (
                "mau_nd_168_2024_gtdb.txt",
                DocumentCreateMeta(
                    so_hieu="168/2024/NĐ-CP",
                    ten_van_ban="[Mẫu kiểm thử] Nghị định 168/2024/NĐ-CP về xử phạt VPHC & trừ điểm GPLX",
                    loai_van_ban="Nghị định",
                    linh_vuc="tai_nguyen_giao_thong",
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
                    linh_vuc="tai_nguyen_giao_thong",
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

    def _to_citations(self, chunks: list[RetrievedChunkScore]) -> list[Citation]:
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
                excerpt=c.content,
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

        # Gộp ứng viên & loại trùng lặp theo chunk_id (giữ điểm tốt nhất của từng chunk)
        merged: dict[str, RetrievedChunkScore] = {}
        for sq, items in zip(sub_queries, batches):
            per_sub_reranked = await self.reranker.rerank(sq, items, top_k=max(3, top_k))
            for item in per_sub_reranked:
                existing = merged.get(item.chunk_id)
                if existing is None or item.rerank_score > existing.rerank_score:
                    merged[item.chunk_id] = item

        # Chấm điểm bổ sung trên câu hỏi gốc để cân bằng thứ tự tổng thể
        candidates = list(merged.values())
        if not candidates:
            return is_scenario, sub_queries, []

        final_reranked = await self.reranker.rerank(query, candidates, top_k=top_k)

        # Nếu là tình huống đa ý định, bảo đảm giữ lại top-1 của mỗi ý có điểm >= ngưỡng
        if is_scenario and len(sub_queries) > 1:
            selected: dict[str, RetrievedChunkScore] = {c.chunk_id: c for c in final_reranked}
            for item in sorted(candidates, key=lambda x: x.rerank_score, reverse=True):
                if len(selected) >= top_k:
                    break
                if item.chunk_id not in selected and item.rerank_score >= self.settings.rerank_confidence_threshold:
                    selected[item.chunk_id] = item
            # Ưu tiên giữ ứng viên tốt nhất của từng câu hỏi con ngay cả khi điểm global bị loãng
            for sq, items in zip(sub_queries, batches):
                if not items:
                    continue
                top_sub = await self.reranker.rerank(sq, items, top_k=1)
                if top_sub and top_sub[0].rerank_score >= self.settings.rerank_confidence_threshold:
                    selected[top_sub[0].chunk_id] = top_sub[0]
            ordered = sorted(selected.values(), key=lambda x: (x.rerank_score, x.rrf_score), reverse=True)
            return is_scenario, sub_queries, ordered[: max(top_k, len(sub_queries))]

        return is_scenario, sub_queries, final_reranked

    async def answer(self, request: ChatRequest, log: bool = True) -> ChatResponse:
        start = time.perf_counter()

        if request.mode == "naive":
            # Baseline Naive RAG: fixed-size chunking + Vector Search thuần, không tách ý, không reranker
            chunks = await asyncio.to_thread(
                self.retriever.search,
                request.query,
                "fixed",
                "vector",
                request.only_effective,
                request.top_k,
                request.linh_vuc,
            )
            citations = self._to_citations(chunks)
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
                self.store.log_chat(
                    request.query, "naive", False, False, [request.query], answer_text, latency_ms
                )
            return resp

        is_scenario, sub_queries, chunks = await self._retrieve_and_rerank_hybrid(
            request.query, request.only_effective, request.top_k, request.linh_vuc
        )
        best_score = max((c.rerank_score for c in chunks), default=0.0)
        threshold = self.settings.rerank_confidence_threshold

        # Kiểm tra ngưỡng tin cậy chống ảo giác
        if not chunks or best_score < threshold:
            used_crag = False
            answer_text = REFUSAL_MESSAGE
            if request.enable_crag:
                used_crag, crag_text = await asyncio.to_thread(
                    self.llm.generate_crag_answer, request.query
                )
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
                self.store.log_chat(
                    request.query, "hybrid", not used_crag, used_crag, sub_queries, answer_text, latency_ms
                )
            return resp

        # Lọc các đoạn đủ ngưỡng tin cậy (giữ ít nhất top-1 đã qua ngưỡng)
        kept = [c for c in chunks if c.rerank_score >= threshold * 0.78] or chunks[:1]
        citations = self._to_citations(kept)
        answer_text, used_provider = await asyncio.to_thread(
            self.llm.generate_answer_with_meta, request.query, citations, sub_queries
        )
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
            self.store.log_chat(
                request.query, "hybrid", False, False, sub_queries, answer_text, latency_ms
            )
        return resp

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
