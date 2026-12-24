import logging
import uuid
from typing import Literal, Optional

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import Settings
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
    """

    def __init__(self, settings: Settings, embedding_service: EmbeddingService) -> None:
        self.settings = settings
        self.embedder = embedding_service
        self.backend: Literal["memory", "qdrant"] = settings.vector_backend
        self.qdrant = None

        self._chunks: dict[str, dict[str, ChunkItem]] = {"structure": {}, "fixed": {}}
        self._vectors: dict[str, dict[str, np.ndarray]] = {"structure": {}, "fixed": {}}
        self._bm25_order: dict[str, list[str]] = {"structure": [], "fixed": []}
        self._bm25_models: dict[str, Optional[BM25Okapi]] = {"structure": None, "fixed": None}

        if self.backend == "qdrant":
            try:
                from qdrant_client import QdrantClient
                from qdrant_client.models import Distance, VectorParams

                client = QdrantClient(url=settings.qdrant_url, timeout=5.0)
                if not client.collection_exists(settings.qdrant_collection):
                    client.create_collection(
                        collection_name=settings.qdrant_collection,
                        vectors_config=VectorParams(size=settings.embedding_dim, distance=Distance.COSINE),
                    )
                self.qdrant = client
            except Exception as exc:
                logger.warning("Không kết nối được Qdrant (%s), fallback vector backend 'memory'.", exc)
                self.backend = "memory"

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

    def sync_all_chunks(self, chunks: list[ChunkItem]) -> None:
        """Đồng bộ toàn bộ index từ SQLite (gọi khi khởi động hoặc sau khi nạp/xóa/cập nhật)."""
        self._chunks = {"structure": {}, "fixed": {}}
        self._vectors = {"structure": {}, "fixed": {}}

        if not chunks:
            self._rebuild_bm25("structure")
            self._rebuild_bm25("fixed")
            return

        texts = [c.content for c in chunks]
        vectors = self.embedder.embed_texts(texts)

        qdrant_points = []
        for chunk, vec in zip(chunks, vectors):
            arr = np.asarray(vec, dtype=np.float32)
            self._chunks[chunk.strategy][chunk.chunk_id] = chunk
            self._vectors[chunk.strategy][chunk.chunk_id] = arr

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
                            "trang_thai": chunk.trang_thai,
                        },
                    )
                )

        if self.backend == "qdrant" and self.qdrant is not None and qdrant_points:
            try:
                self.qdrant.upsert(collection_name=self.settings.qdrant_collection, points=qdrant_points)
            except Exception as exc:
                logger.warning("Lỗi đồng bộ Qdrant (%s), sử dụng memory index.", exc)

        self._rebuild_bm25("structure")
        self._rebuild_bm25("fixed")

    def add_chunks(self, chunks: list[ChunkItem]) -> None:
        if not chunks:
            return
        texts = [c.content for c in chunks]
        vectors = self.embedder.embed_texts(texts)
        touched_strategies: set[str] = set()
        qdrant_points = []

        for chunk, vec in zip(chunks, vectors):
            arr = np.asarray(vec, dtype=np.float32)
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
                            "trang_thai": chunk.trang_thai,
                        },
                    )
                )

        if self.backend == "qdrant" and self.qdrant is not None and qdrant_points:
            try:
                self.qdrant.upsert(collection_name=self.settings.qdrant_collection, points=qdrant_points)
            except Exception as exc:
                logger.warning("Lỗi upsert Qdrant (%s).", exc)

        for st in touched_strategies:
            self._rebuild_bm25(st)

    def remove_document(self, doc_id: str) -> None:
        for strategy in ("structure", "fixed"):
            to_del = [cid for cid, c in self._chunks[strategy].items() if c.doc_id == doc_id]
            for cid in to_del:
                self._chunks[strategy].pop(cid, None)
                self._vectors[strategy].pop(cid, None)
            self._rebuild_bm25(strategy)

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
            for chunk in self._chunks[strategy].values():
                if chunk.doc_id == doc_id:
                    chunk.trang_thai = trang_thai  # type: ignore[assignment]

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

    def _vector_search(
        self, query: str, strategy: str, only_effective: bool, top_k: int
    ) -> list[tuple[str, float]]:
        chunk_map = self._chunks[strategy]
        if not chunk_map:
            return []

        q_vec = np.asarray(self.embedder.embed_query(query), dtype=np.float32)

        if self.backend == "qdrant" and self.qdrant is not None:
            try:
                from qdrant_client.models import FieldCondition, Filter, MatchValue

                must = [FieldCondition(key="strategy", match=MatchValue(value=strategy))]
                if only_effective:
                    must.append(FieldCondition(key="trang_thai", match=MatchValue(value="con_hieu_luc")))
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

        scored: list[tuple[str, float]] = []
        vec_map = self._vectors[strategy]
        for cid, chunk in chunk_map.items():
            if only_effective and chunk.trang_thai != "con_hieu_luc":
                continue
            d_vec = vec_map.get(cid)
            if d_vec is None:
                continue
            sim = float(np.dot(q_vec, d_vec))
            scored.append((cid, sim))
        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def _bm25_search(
        self, query: str, strategy: str, only_effective: bool, top_k: int
    ) -> list[tuple[str, float]]:
        model = self._bm25_models[strategy]
        ids = self._bm25_order[strategy]
        if model is None or not ids:
            return []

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
            val = float(score)
            if val > 0:
                scored.append((cid, val))

        scored.sort(key=lambda item: item[1], reverse=True)
        return scored[:top_k]

    def search(
        self,
        query: str,
        strategy: Literal["structure", "fixed"] = "structure",
        method: Literal["vector", "bm25", "hybrid"] = "hybrid",
        only_effective: bool = True,
        top_k: int = 20,
    ) -> list[RetrievedChunkScore]:
        chunk_map = self._chunks[strategy]
        if not chunk_map:
            return []

        vec_hits = (
            self._vector_search(query, strategy, only_effective, top_k)
            if method in {"vector", "hybrid"}
            else []
        )
        bm25_hits = (
            self._bm25_search(query, strategy, only_effective, top_k)
            if method in {"bm25", "hybrid"}
            else []
        )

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
