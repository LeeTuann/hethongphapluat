import logging
import uuid
from typing import Literal, Optional

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import Settings
from app.db.store import MetadataStore
from app.rag.domains import normalize_domain_id
from app.rag.embeddings import EmbeddingService
from app.rag.tokenizer import tokenize_vietnamese
from app.schemas import ChunkItem, RetrievedChunkScore

logger = logging.getLogger(__name__)


def _point_uuid(chunk_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"vn-legal-rag:{chunk_id}"))


class HybridRetriever:
    """
    Quản lý truy xuất BM25 (tách từ tiếng Việt) + Dense Vector Search (Qdrant hoặc NumPy memory)
    và hợp nhất bảng xếp hạng bằng RRF (Reciprocal Rank Fusion).
    Hỗ trợ:
    - QDRANT_API_KEY cho Qdrant Cloud.
    - Cache vector chuẩn 3NF trong SQLite (chunk_embeddings) để không gọi lại Embedding API khi khởi động lại.
    - search_batch() gộp embedding cho nhiều sub_queries trong 1 lượt gọi API duy nhất.
    """

    def __init__(
        self,
        settings: Settings,
        embedding_service: EmbeddingService,
        store: Optional[MetadataStore] = None,
    ) -> None:
        self.settings = settings
        self.embedder = embedding_service
        self.store = store
        self.backend: Literal["memory", "qdrant"] = settings.vector_backend
        self.qdrant = None

        self._chunks: dict[str, dict[str, ChunkItem]] = {"structure": {}, "fixed": {}}
        self._vectors: dict[str, dict[str, np.ndarray]] = {"structure": {}, "fixed": {}}
        self._vec_ids: dict[str, list[str]] = {"structure": [], "fixed": []}
        self._vec_matrix: dict[str, Optional[np.ndarray]] = {"structure": None, "fixed": None}
        self._vec_effective_mask: dict[str, Optional[np.ndarray]] = {"structure": None, "fixed": None}
        self._vec_domains: dict[str, list[str]] = {"structure": [], "fixed": []}
        self._article_siblings: dict[tuple[str, str], list[ChunkItem]] = {}
        self._bm25_order: dict[str, list[str]] = {"structure": [], "fixed": []}
        self._bm25_models: dict[str, Optional[BM25Okapi]] = {"structure": None, "fixed": None}

        if self.backend == "qdrant":
            try:
                from qdrant_client import QdrantClient

                client = QdrantClient(
                    url=settings.qdrant_url,
                    api_key=settings.qdrant_api_key or None,
                    timeout=5.0,
                )
                self._ensure_qdrant_collection(client)
                self.qdrant = client
            except Exception as exc:
                logger.warning("Không kết nối được Qdrant (%s), fallback vector backend 'memory'.", exc)
                self.backend = "memory"

    def _ensure_qdrant_collection(self, client) -> None:
        from qdrant_client.models import Distance, PayloadSchemaType, VectorParams

        name = self.settings.qdrant_collection
        need_create = not client.collection_exists(name)
        if not need_create:
            try:
                info = client.get_collection(name)
                vectors_cfg = getattr(
                    getattr(getattr(info, "config", None), "params", None), "vectors", None
                )
                existing_size = getattr(vectors_cfg, "size", None)
                if isinstance(existing_size, int) and existing_size != self.embedder.dim:
                    logger.warning(
                        "Qdrant collection '%s' có dim=%d khác embedding hiện tại (%d). Đang tạo lại collection.",
                        name,
                        existing_size,
                        self.embedder.dim,
                    )
                    client.delete_collection(name)
                    need_create = True
            except Exception as exc:
                logger.warning("Không đọc được cấu hình collection Qdrant (%s).", exc)

        if need_create:
            client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=self.embedder.dim, distance=Distance.COSINE),
            )
            for field in ("strategy", "trang_thai", "linh_vuc", "doc_id"):
                try:
                    client.create_payload_index(
                        collection_name=name,
                        field_name=field,
                        field_schema=PayloadSchemaType.KEYWORD,
                    )
                except Exception as exc:
                    logger.debug("Bỏ qua tạo payload index '%s' (%s).", field, exc)

    def _rebuild_vector_matrix(self, strategy: str) -> None:
        chunk_map = self._chunks[strategy]
        vec_map = self._vectors[strategy]
        ids: list[str] = []
        rows: list[np.ndarray] = []
        effective_flags: list[bool] = []
        domains: list[str] = []
        for cid, chunk in chunk_map.items():
            vec = vec_map.get(cid)
            if vec is None:
                continue
            ids.append(cid)
            rows.append(np.asarray(vec, dtype=np.float32))
            effective_flags.append(chunk.trang_thai == "con_hieu_luc")
            domains.append(chunk.linh_vuc)

        if not ids:
            self._vec_ids[strategy] = []
            self._vec_matrix[strategy] = None
            self._vec_effective_mask[strategy] = None
            self._vec_domains[strategy] = []
            return

        self._vec_ids[strategy] = ids
        self._vec_matrix[strategy] = np.ascontiguousarray(np.vstack(rows), dtype=np.float32)
        self._vec_effective_mask[strategy] = np.asarray(effective_flags, dtype=bool)
        self._vec_domains[strategy] = domains

    def _rebuild_article_siblings(self) -> None:
        groups: dict[tuple[str, str], list[ChunkItem]] = {}
        for chunk in self._chunks["structure"].values():
            if not chunk.dieu:
                continue
            groups.setdefault((chunk.doc_id, chunk.dieu), []).append(chunk)
        for key, items in groups.items():
            items.sort(key=lambda c: c.chunk_index)
        self._article_siblings = groups

    def get_article_siblings(self, doc_id: str, dieu: str) -> list[ChunkItem]:
        return self._article_siblings.get((doc_id, dieu), [])

    def _rebuild_bm25(self, strategy: str) -> None:
        chunk_map = self._chunks[strategy]
        if not chunk_map:
            self._bm25_order[strategy] = []
            self._bm25_models[strategy] = None
            return
        ids = list(chunk_map.keys())
        corpus = [tokenize_vietnamese(chunk_map[cid].content, drop_stopwords=True) or ["_empty_"] for cid in ids]
        self._bm25_order[strategy] = ids
        self._bm25_models[strategy] = BM25Okapi(corpus)

    def _get_or_compute_embeddings(self, chunks: list[ChunkItem]) -> tuple[list[np.ndarray], set[str]]:
        """Lấy vector từ SQLite cache dạng NumPy zero-copy nếu đã có; chỉ gọi Embedding API cho các chunk mới."""
        if not chunks:
            return [], set()

        model_key = self.embedder.model_key
        chunk_ids = [c.chunk_id for c in chunks]
        cached: dict[str, np.ndarray] = {}
        if self.store is not None:
            cached = self.store.get_chunk_embeddings_numpy(chunk_ids, model_key)

        missing_chunks = [c for c in chunks if c.chunk_id not in cached]
        newly_computed_ids: set[str] = set()

        if missing_chunks:
            # Lưu cache SQLite ngay sau từng lô 100 chunks (checkpointing) để không mất tiến độ nếu gặp lỗi 429 giữa chừng
            batch_size = 100
            for start in range(0, len(missing_chunks), batch_size):
                batch_chunks = missing_chunks[start : start + batch_size]
                new_vecs = self.embedder.embed_texts([c.content for c in batch_chunks])
                to_save: dict[str, np.ndarray] = {}
                for chunk, vec in zip(batch_chunks, new_vecs):
                    arr = np.asarray(vec, dtype=np.float32)
                    cached[chunk.chunk_id] = arr
                    to_save[chunk.chunk_id] = arr
                    newly_computed_ids.add(chunk.chunk_id)
                if self.store is not None and to_save:
                    self.store.save_chunk_embeddings(to_save, model_key, self.embedder.dim)

        return [cached[c.chunk_id] for c in chunks], newly_computed_ids

    def _upsert_qdrant_points(self, points: list) -> None:
        if not points or self.backend != "qdrant" or self.qdrant is None:
            return
        batch_size = 100
        for start in range(0, len(points), batch_size):
            batch = points[start : start + batch_size]
            self.qdrant.upsert(collection_name=self.settings.qdrant_collection, points=batch)

    def sync_all_chunks(self, chunks: list[ChunkItem]) -> None:
        """Đồng bộ toàn bộ index từ SQLite (tận dụng cache vector, tránh gọi lại Embedding API)."""
        self._chunks = {"structure": {}, "fixed": {}}
        self._vectors = {"structure": {}, "fixed": {}}

        if not chunks:
            self._rebuild_vector_matrix("structure")
            self._rebuild_vector_matrix("fixed")
            self._rebuild_article_siblings()
            self._rebuild_bm25("structure")
            self._rebuild_bm25("fixed")
            return

        vectors, newly_computed_ids = self._get_or_compute_embeddings(chunks)

        # Kiểm tra Qdrant đã đồng bộ đủ điểm chưa để tránh upsert thừa khi restart
        need_full_qdrant_sync = False
        if self.backend == "qdrant" and self.qdrant is not None:
            try:
                info = self.qdrant.get_collection(self.settings.qdrant_collection)
                existing_count = int(getattr(info, "points_count", 0) or 0)
                need_full_qdrant_sync = existing_count < len(chunks)
            except Exception:
                need_full_qdrant_sync = True

        qdrant_points = []
        for chunk, arr in zip(chunks, vectors):
            self._chunks[chunk.strategy][chunk.chunk_id] = chunk
            self._vectors[chunk.strategy][chunk.chunk_id] = arr

            if (
                self.backend == "qdrant"
                and self.qdrant is not None
                and (need_full_qdrant_sync or chunk.chunk_id in newly_computed_ids)
            ):
                from qdrant_client.models import PointStruct

                qdrant_points.append(
                    PointStruct(
                        id=_point_uuid(chunk.chunk_id),
                        vector=arr.tolist(),
                        payload={
                            "chunk_id": chunk.chunk_id,
                            "doc_id": chunk.doc_id,
                            "strategy": chunk.strategy,
                            "linh_vuc": chunk.linh_vuc,
                            "trang_thai": chunk.trang_thai,
                        },
                    )
                )

        if qdrant_points:
            try:
                self._upsert_qdrant_points(qdrant_points)
            except Exception as exc:
                logger.warning("Lỗi đồng bộ Qdrant (%s), sử dụng memory index.", exc)

        self._rebuild_vector_matrix("structure")
        self._rebuild_vector_matrix("fixed")
        self._rebuild_article_siblings()
        self._rebuild_bm25("structure")
        self._rebuild_bm25("fixed")

    def add_chunks(self, chunks: list[ChunkItem]) -> None:
        if not chunks:
            return
        vectors, _ = self._get_or_compute_embeddings(chunks)
        touched_strategies: set[str] = set()
        qdrant_points = []

        for chunk, arr in zip(chunks, vectors):
            self._chunks[chunk.strategy][chunk.chunk_id] = chunk
            self._vectors[chunk.strategy][chunk.chunk_id] = arr
            touched_strategies.add(chunk.strategy)

            if self.backend == "qdrant" and self.qdrant is not None:
                from qdrant_client.models import PointStruct

                qdrant_points.append(
                    PointStruct(
                        id=_point_uuid(chunk.chunk_id),
                        vector=arr.tolist(),
                        payload={
                            "chunk_id": chunk.chunk_id,
                            "doc_id": chunk.doc_id,
                            "strategy": chunk.strategy,
                            "linh_vuc": chunk.linh_vuc,
                            "trang_thai": chunk.trang_thai,
                        },
                    )
                )

        if qdrant_points:
            try:
                self._upsert_qdrant_points(qdrant_points)
            except Exception as exc:
                logger.warning("Lỗi upsert Qdrant (%s).", exc)

        for st in touched_strategies:
            self._rebuild_vector_matrix(st)
            self._rebuild_bm25(st)
        if "structure" in touched_strategies:
            self._rebuild_article_siblings()

    def remove_document(self, doc_id: str) -> None:
        for strategy in ("structure", "fixed"):
            to_del = [cid for cid, c in self._chunks[strategy].items() if c.doc_id == doc_id]
            for cid in to_del:
                self._chunks[strategy].pop(cid, None)
                self._vectors[strategy].pop(cid, None)
            self._rebuild_vector_matrix(strategy)
            self._rebuild_bm25(strategy)
        self._rebuild_article_siblings()

        if self.backend == "qdrant" and self.qdrant is not None:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                self.qdrant.delete(
                    collection_name=self.settings.qdrant_collection,
                    points_selector=Filter(
                        must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]
                    ),
                )
            except Exception as exc:
                logger.warning("Lỗi xóa vector Qdrant cho doc_id=%s: %s", doc_id, exc)

    def update_document_status(self, doc_id: str, trang_thai: str) -> None:
        for strategy in ("structure", "fixed"):
            chunk_map = self._chunks[strategy]
            for chunk in chunk_map.values():
                if chunk.doc_id == doc_id:
                    chunk.trang_thai = trang_thai  # type: ignore[assignment]
            ids = self._vec_ids[strategy]
            if ids:
                self._vec_effective_mask[strategy] = np.asarray(
                    [chunk_map[cid].trang_thai == "con_hieu_luc" for cid in ids],
                    dtype=bool,
                )

        if self.backend == "qdrant" and self.qdrant is not None:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                self.qdrant.set_payload(
                    collection_name=self.settings.qdrant_collection,
                    payload={"trang_thai": trang_thai},
                    points=Filter(must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]),
                )
            except Exception as exc:
                logger.warning("Lỗi cập nhật trạng thái Qdrant cho doc_id=%s: %s", doc_id, exc)

    def _vector_search_with_vec(
        self,
        q_vec: np.ndarray,
        strategy: str,
        only_effective: bool,
        top_k: int,
        linh_vuc: str = "",
    ) -> list[tuple[str, float]]:
        chunk_map = self._chunks[strategy]
        if not chunk_map:
            return []
        domain_filter = normalize_domain_id(linh_vuc) if linh_vuc and linh_vuc.strip() else ""

        if self.backend == "qdrant" and self.qdrant is not None:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                must = [FieldCondition(key="strategy", match=MatchValue(value=strategy))]
                if only_effective:
                    must.append(FieldCondition(key="trang_thai", match=MatchValue(value="con_hieu_luc")))
                if domain_filter:
                    must.append(FieldCondition(key="linh_vuc", match=MatchValue(value=domain_filter)))
                hits = self.qdrant.query_points(
                    collection_name=self.settings.qdrant_collection,
                    query=q_vec.tolist(),
                    query_filter=Filter(must=must),
                    limit=top_k,
                ).points
                return [
                    (str(p.payload["chunk_id"]), float(p.score))
                    for p in hits
                    if p.payload and str(p.payload.get("chunk_id")) in chunk_map
                ]
            except Exception as exc:
                logger.warning("Lỗi query Qdrant (%s), fallback memory cosine.", exc)

        M = self._vec_matrix[strategy]
        ids = self._vec_ids[strategy]
        if M is None or len(ids) == 0 or M.shape[1] != q_vec.shape[0]:
            return []

        sims = M @ np.asarray(q_vec, dtype=np.float32)
        mask = np.ones(len(ids), dtype=bool)
        if only_effective and self._vec_effective_mask[strategy] is not None:
            mask &= self._vec_effective_mask[strategy]
        if domain_filter:
            mask &= np.fromiter(
                (d == domain_filter for d in self._vec_domains[strategy]),
                dtype=bool,
                count=len(ids),
            )
        if not np.any(mask):
            return []

        masked = np.where(mask, sims, -np.inf)
        valid_count = int(np.count_nonzero(mask))
        k = min(top_k, valid_count)
        if k <= 0:
            return []
        if k < len(masked):
            top_idx = np.argpartition(masked, -k)[-k:]
            top_idx = top_idx[np.argsort(masked[top_idx])[::-1]]
        else:
            top_idx = np.argsort(masked)[::-1][:k]

        return [
            (ids[int(i)], float(masked[int(i)]))
            for i in top_idx
            if np.isfinite(masked[int(i)])
        ]

    def _bm25_search(
        self,
        query: str,
        strategy: str,
        only_effective: bool,
        top_k: int,
        linh_vuc: str = "",
    ) -> list[tuple[str, float]]:
        model = self._bm25_models[strategy]
        ids = self._bm25_order[strategy]
        if model is None or not ids:
            return []
        domain_filter = normalize_domain_id(linh_vuc) if linh_vuc and linh_vuc.strip() else ""

        q_tokens = tokenize_vietnamese(query, drop_stopwords=True)
        if not q_tokens:
            return []

        raw_scores = model.get_scores(q_tokens)
        chunk_map = self._chunks[strategy]
        scored: list[tuple[str, float]] = []
        for cid, score in zip(ids, raw_scores):
            chunk = chunk_map.get(cid)
            if chunk is None:
                continue
            if only_effective and chunk.trang_thai != "con_hieu_luc":
                continue
            if domain_filter and chunk.linh_vuc != domain_filter:
                continue
            val = float(score)
            if val > 0:
                scored.append((cid, val))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def _fuse_results(
        self,
        chunk_map: dict[str, ChunkItem],
        vec_hits: list[tuple[str, float]],
        bm25_hits: list[tuple[str, float]],
        method: Literal["vector", "bm25", "hybrid"],
        top_k: int,
    ) -> list[RetrievedChunkScore]:
        vec_scores = {cid: s for cid, s in vec_hits}
        bm25_scores = {cid: s for cid, s in bm25_hits}
        rrf_scores: dict[str, float] = {}
        k = self.settings.rrf_k

        if method == "vector":
            for cid, s in vec_hits:
                rrf_scores[cid] = max(0.0, s)
        elif method == "bm25":
            for cid, s in bm25_hits:
                rrf_scores[cid] = s
        else:
            for rank, (cid, _) in enumerate(vec_hits, start=1):
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)
            for rank, (cid, _) in enumerate(bm25_hits, start=1):
                rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (k + rank)

        ordered = sorted(rrf_scores.items(), key=lambda item: item[1], reverse=True)[:top_k]
        results: list[RetrievedChunkScore] = []
        for cid, rrf in ordered:
            chunk = chunk_map[cid]
            results.append(
                RetrievedChunkScore(
                    chunk_id=chunk.chunk_id,
                    doc_id=chunk.doc_id,
                    so_hieu=chunk.so_hieu,
                    ten_van_ban=chunk.ten_van_ban,
                    linh_vuc=chunk.linh_vuc,
                    dieu=chunk.dieu,
                    khoan=chunk.khoan,
                    trang_thai=chunk.trang_thai,
                    source_url=chunk.source_url,
                    is_table=chunk.is_table,
                    content=chunk.content,
                    bm25_score=round(bm25_scores.get(cid, 0.0), 4),
                    vector_score=round(vec_scores.get(cid, 0.0), 4),
                    rrf_score=round(rrf, 6),
                    rerank_score=0.0,
                )
            )
        return results

    def search_batch(
        self,
        queries: list[str],
        strategy: Literal["structure", "fixed"] = "structure",
        method: Literal["vector", "bm25", "hybrid"] = "hybrid",
        only_effective: bool = True,
        top_k: int = 20,
        linh_vuc: str = "",
    ) -> list[list[RetrievedChunkScore]]:
        """Gộp embed_texts() thành 1 lệnh batch duy nhất cho tất cả sub_queries."""
        if not queries:
            return []
        chunk_map = self._chunks[strategy]
        if not chunk_map:
            return [[] for _ in queries]

        q_vecs: list[Optional[np.ndarray]]
        if method in {"vector", "hybrid"}:
            raw_vecs = self.embedder.embed_texts(queries)
            q_vecs = [np.asarray(v, dtype=np.float32) for v in raw_vecs]
        else:
            q_vecs = [None for _ in queries]

        batches: list[list[RetrievedChunkScore]] = []
        for query, q_vec in zip(queries, q_vecs):
            vec_hits = (
                self._vector_search_with_vec(q_vec, strategy, only_effective, top_k, linh_vuc=linh_vuc)
                if q_vec is not None
                else []
            )
            bm25_hits = (
                self._bm25_search(query, strategy, only_effective, top_k, linh_vuc=linh_vuc)
                if method in {"bm25", "hybrid"}
                else []
            )
            batches.append(self._fuse_results(chunk_map, vec_hits, bm25_hits, method, top_k))
        return batches

    def search(
        self,
        query: str,
        strategy: Literal["structure", "fixed"] = "structure",
        method: Literal["vector", "bm25", "hybrid"] = "hybrid",
        only_effective: bool = True,
        top_k: int = 20,
        linh_vuc: str = "",
    ) -> list[RetrievedChunkScore]:
        return self.search_batch(
            [query], strategy, method, only_effective, top_k, linh_vuc=linh_vuc
        )[0]
