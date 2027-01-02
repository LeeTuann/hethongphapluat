import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

import numpy as np

from app.rag.domains import (
    DEFAULT_DOMAIN_ID,
    LEGAL_DOMAINS,
    LEGACY_DOMAIN_ALIASES,
    OFFICIAL_LAW_CATALOG,
    normalize_domain_id,
)
from app.schemas import (
    ChunkItem,
    DocumentCreateMeta,
    DocumentInfo,
    LegalDomainInfo,
    SyncRunInfo,
    TrangThaiHieuLuc,
)


class MetadataStore:
    """
    Lưu trữ văn bản pháp luật, chunks và lịch sử truy vấn bằng SQLite đạt chuẩn 3NF:
    - documents: khóa tự nhiên UNIQUE (so_hieu) + FK tự tham chiếu replaced_by_doc_id.
    - chunks: loại bỏ hoàn toàn các cột lặp từ documents (so_hieu, ten_van_ban, trang_thai, source_url);
              truy xuất thông qua INNER JOIN documents.
    - chat_logs & chat_log_sub_queries: tách danh sách truy vấn con khỏi JSON để đạt chuẩn 1NF.
    """

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _table_columns(self, conn: sqlite3.Connection, table_name: str) -> set[str]:
        rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
        return {str(r["name"]) for r in rows}

    def _init_schema(self) -> None:
        with self._connect() as conn:
            # Nếu file SQLite cục bộ còn schema MVP cũ (chưa chuẩn hóa 3NF), tạo lại sạch
            chunk_cols = self._table_columns(conn, "chunks")
            chat_cols = self._table_columns(conn, "chat_logs")
            if ("trang_thai" in chunk_cols) or ("sub_queries_json" in chat_cols):
                conn.executescript(
                    """
                    PRAGMA foreign_keys = OFF;
                    DROP TABLE IF EXISTS chat_log_sub_queries;
                    DROP TABLE IF EXISTS chat_logs;
                    DROP TABLE IF EXISTS chunks;
                    DROP TABLE IF EXISTS documents;
                    PRAGMA foreign_keys = ON;
                    """
                )

            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS legal_domains (
                    domain_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    representative_laws TEXT NOT NULL,
                    description TEXT NOT NULL,
                    sort_order INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    replaced_by_doc_id TEXT NULL,
                    so_hieu TEXT NOT NULL UNIQUE,
                    ten_van_ban TEXT NOT NULL,
                    loai_van_ban TEXT NOT NULL DEFAULT 'Nghị định',
                    linh_vuc TEXT NOT NULL DEFAULT 'giao_thong',
                    ngay_ban_hanh TEXT NOT NULL DEFAULT '',
                    ngay_hieu_luc TEXT NOT NULL DEFAULT '',
                    trang_thai TEXT NOT NULL DEFAULT 'con_hieu_luc',
                    source_url TEXT NOT NULL DEFAULT '',
                    filename TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (replaced_by_doc_id) REFERENCES documents (doc_id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    chuong TEXT NOT NULL DEFAULT '',
                    dieu TEXT NOT NULL DEFAULT '',
                    khoan TEXT NOT NULL DEFAULT '',
                    is_table INTEGER NOT NULL DEFAULT 0,
                    chunk_index INTEGER NOT NULL DEFAULT 0,
                    content TEXT NOT NULL,
                    UNIQUE (doc_id, strategy, chunk_index),
                    FOREIGN KEY (doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_doc_strategy
                ON chunks (doc_id, strategy);

                CREATE INDEX IF NOT EXISTS idx_documents_trang_thai
                ON documents (trang_thai);

                CREATE INDEX IF NOT EXISTS idx_documents_linh_vuc
                ON documents (linh_vuc);

                CREATE TABLE IF NOT EXISTS chat_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    refused INTEGER NOT NULL DEFAULT 0,
                    used_crag INTEGER NOT NULL DEFAULT 0,
                    answer TEXT NOT NULL,
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chat_log_sub_queries (
                    sub_query_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    log_id INTEGER NOT NULL,
                    seq_order INTEGER NOT NULL,
                    sub_query TEXT NOT NULL,
                    UNIQUE (log_id, seq_order),
                    FOREIGN KEY (log_id) REFERENCES chat_logs (log_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS chunk_embeddings (
                    chunk_id TEXT NOT NULL,
                    model_key TEXT NOT NULL,
                    dim INTEGER NOT NULL,
                    vector_blob BLOB NOT NULL,
                    PRIMARY KEY (chunk_id, model_key),
                    FOREIGN KEY (chunk_id) REFERENCES chunks (chunk_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS sync_logs (
                    sync_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trigger TEXT NOT NULL DEFAULT 'manual',
                    status TEXT NOT NULL DEFAULT 'ok',
                    checked_at TEXT NOT NULL,
                    added_count INTEGER NOT NULL DEFAULT 0,
                    skipped_count INTEGER NOT NULL DEFAULT 0,
                    failed_count INTEGER NOT NULL DEFAULT 0,
                    summary TEXT NOT NULL DEFAULT '',
                    details_json TEXT NOT NULL DEFAULT '{}'
                );
                """
            )

            # Seed chuẩn 6 nhóm pháp luật Việt Nam vào bảng danh mục 3NF legal_domains
            conn.executemany(
                """
                INSERT INTO legal_domains (domain_id, name, representative_laws, description, sort_order)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(domain_id) DO UPDATE SET
                    name = excluded.name,
                    representative_laws = excluded.representative_laws,
                    description = excluded.description,
                    sort_order = excluded.sort_order
                """,
                [
                    (d.domain_id, d.name, d.representative_laws, d.description, d.sort_order)
                    for d in LEGAL_DOMAINS
                ],
            )

            # Dọn các nhóm cũ không còn trong 6 nhóm demo chuẩn
            placeholders = ",".join("?" for _ in LEGAL_DOMAINS)
            conn.execute(
                f"DELETE FROM legal_domains WHERE domain_id NOT IN ({placeholders})",
                [d.domain_id for d in LEGAL_DOMAINS],
            )

            # Đồng bộ chính xác lĩnh vực theo catalog chính thức trước khi chạy alias cũ
            # để tách đúng Đất đai/Môi trường -> dat_dai_moi_truong, Xuất nhập cảnh/ĐƯQT -> hanh_chinh.
            for spec in OFFICIAL_LAW_CATALOG:
                conn.execute(
                    "UPDATE documents SET linh_vuc = ? WHERE upper(so_hieu) = ?",
                    (spec.domain_id, spec.so_hieu.strip().upper()),
                )

            # Chuẩn hóa tự động các mã lĩnh vực cũ còn lại (tai_nguyen_giao_thong -> giao_thong...)
            for legacy_key, target_id in LEGACY_DOMAIN_ALIASES.items():
                conn.execute(
                    "UPDATE documents SET linh_vuc = ? WHERE lower(linh_vuc) = ?",
                    (target_id, legacy_key),
                )

    def get_chunk_embeddings_numpy(
        self, chunk_ids: list[str], model_key: str
    ) -> dict[str, np.ndarray]:
        if not chunk_ids:
            return {}
        result: dict[str, np.ndarray] = {}
        batch_size = 500
        with self._connect() as conn:
            for start in range(0, len(chunk_ids), batch_size):
                batch = chunk_ids[start : start + batch_size]
                placeholders = ",".join("?" for _ in batch)
                rows = conn.execute(
                    f"SELECT chunk_id, dim, vector_blob FROM chunk_embeddings "
                    f"WHERE model_key = ? AND chunk_id IN ({placeholders})",
                    [model_key, *batch],
                ).fetchall()
                for r in rows:
                    arr = np.frombuffer(r["vector_blob"], dtype=np.float32).copy()
                    if arr.size == int(r["dim"]):
                        result[str(r["chunk_id"])] = arr
        return result

    def get_chunk_embeddings(self, chunk_ids: list[str], model_key: str) -> dict[str, list[float]]:
        return {
            cid: arr.tolist()
            for cid, arr in self.get_chunk_embeddings_numpy(chunk_ids, model_key).items()
        }

    def save_chunk_embeddings(
        self, vectors: dict[str, list[float] | np.ndarray], model_key: str, dim: int
    ) -> None:
        if not vectors:
            return
        rows = [
            (cid, model_key, dim, np.asarray(vec, dtype=np.float32).tobytes())
            for cid, vec in vectors.items()
        ]
        with self._connect() as conn:
            conn.executemany(
                """
                INSERT INTO chunk_embeddings (chunk_id, model_key, dim, vector_blob)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(chunk_id, model_key) DO UPDATE SET
                    dim = excluded.dim,
                    vector_blob = excluded.vector_blob
                """,
                rows,
            )

    def _resolve_replacement_doc_id(
        self, conn: sqlite3.Connection, ref: str, current_doc_id: str
    ) -> Optional[str]:
        value = (ref or "").strip()
        if not value:
            return None
        row = conn.execute(
            "SELECT doc_id FROM documents WHERE (doc_id = ? OR so_hieu = ?) AND doc_id != ? LIMIT 1",
            (value, value, current_doc_id),
        ).fetchone()
        return str(row["doc_id"]) if row else None

    def upsert_document(self, doc_id: str, filename: str, meta: DocumentCreateMeta) -> DocumentInfo:
        created_at = datetime.now(timezone.utc).isoformat()
        normalized_domain = normalize_domain_id(meta.linh_vuc)
        with self._connect() as conn:
            replaced_by_id = self._resolve_replacement_doc_id(conn, meta.van_ban_thay_the, doc_id)
            conn.execute(
                """
                INSERT INTO documents (
                    doc_id, replaced_by_doc_id, so_hieu, ten_van_ban, loai_van_ban, linh_vuc,
                    ngay_ban_hanh, ngay_hieu_luc, trang_thai, source_url, filename, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    replaced_by_doc_id = excluded.replaced_by_doc_id,
                    so_hieu = excluded.so_hieu,
                    ten_van_ban = excluded.ten_van_ban,
                    loai_van_ban = excluded.loai_van_ban,
                    linh_vuc = excluded.linh_vuc,
                    ngay_ban_hanh = excluded.ngay_ban_hanh,
                    ngay_hieu_luc = excluded.ngay_hieu_luc,
                    trang_thai = excluded.trang_thai,
                    source_url = excluded.source_url,
                    filename = excluded.filename
                """,
                (
                    doc_id,
                    replaced_by_id,
                    meta.so_hieu,
                    meta.ten_van_ban,
                    meta.loai_van_ban,
                    normalized_domain,
                    meta.ngay_ban_hanh,
                    meta.ngay_hieu_luc,
                    meta.trang_thai,
                    meta.source_url,
                    filename,
                    created_at,
                ),
            )
        doc = self.get_document(doc_id)
        assert doc is not None
        return doc

    def replace_chunks(self, doc_id: str, chunks: list[ChunkItem]) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            conn.executemany(
                """
                INSERT INTO chunks (
                    chunk_id, doc_id, strategy, chuong, dieu, khoan,
                    is_table, chunk_index, content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c.chunk_id,
                        c.doc_id,
                        c.strategy,
                        c.chuong,
                        c.dieu,
                        c.khoan,
                        1 if c.is_table else 0,
                        c.chunk_index,
                        c.content,
                    )
                    for c in chunks
                ],
            )

    def _row_to_doc(self, row: sqlite3.Row, counts: dict[str, int]) -> DocumentInfo:
        return DocumentInfo(
            doc_id=row["doc_id"],
            so_hieu=row["so_hieu"],
            ten_van_ban=row["ten_van_ban"],
            loai_van_ban=row["loai_van_ban"],
            linh_vuc=row["linh_vuc"],
            ngay_ban_hanh=row["ngay_ban_hanh"],
            ngay_hieu_luc=row["ngay_hieu_luc"],
            trang_thai=row["trang_thai"],
            van_ban_thay_the=row["van_ban_thay_the"] or "",
            source_url=row["source_url"],
            filename=row["filename"],
            created_at=row["created_at"],
            structure_chunk_count=counts.get("structure", 0),
            fixed_chunk_count=counts.get("fixed", 0),
        )

    def _get_chunk_counts(self, conn: sqlite3.Connection) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        rows = conn.execute(
            "SELECT doc_id, strategy, COUNT(*) AS cnt FROM chunks GROUP BY doc_id, strategy"
        ).fetchall()
        for row in rows:
            result.setdefault(row["doc_id"], {})[row["strategy"]] = int(row["cnt"])
        return result

    _DOC_SELECT_SQL = """
        SELECT
            d.doc_id, d.replaced_by_doc_id, d.so_hieu, d.ten_van_ban,
            d.loai_van_ban, d.linh_vuc, d.ngay_ban_hanh, d.ngay_hieu_luc,
            d.trang_thai, COALESCE(rep.so_hieu, '') AS van_ban_thay_the,
            d.source_url, d.filename, d.created_at
        FROM documents d
        LEFT JOIN documents rep ON d.replaced_by_doc_id = rep.doc_id
    """

    def list_documents(self, linh_vuc: Optional[str] = None) -> list[DocumentInfo]:
        with self._connect() as conn:
            counts_map = self._get_chunk_counts(conn)
            if linh_vuc and linh_vuc.strip():
                domain_id = normalize_domain_id(linh_vuc)
                rows = conn.execute(
                    f"{self._DOC_SELECT_SQL} WHERE d.linh_vuc = ? ORDER BY d.created_at DESC",
                    (domain_id,),
                ).fetchall()
            else:
                rows = conn.execute(f"{self._DOC_SELECT_SQL} ORDER BY d.created_at DESC").fetchall()
            return [self._row_to_doc(r, counts_map.get(r["doc_id"], {})) for r in rows]

    def list_domains_with_counts(self) -> list[LegalDomainInfo]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    ld.domain_id,
                    ld.name,
                    ld.representative_laws,
                    ld.description,
                    COUNT(DISTINCT d.doc_id) AS document_count,
                    COUNT(c.chunk_id) AS chunk_count
                FROM legal_domains ld
                LEFT JOIN documents d ON d.linh_vuc = ld.domain_id
                LEFT JOIN chunks c ON c.doc_id = d.doc_id AND c.strategy = 'structure'
                GROUP BY ld.domain_id, ld.name, ld.representative_laws, ld.description, ld.sort_order
                ORDER BY ld.sort_order ASC
                """
            ).fetchall()
            return [
                LegalDomainInfo(
                    domain_id=str(r["domain_id"]),
                    name=str(r["name"]),
                    representative_laws=str(r["representative_laws"]),
                    description=str(r["description"]),
                    document_count=int(r["document_count"] or 0),
                    chunk_count=int(r["chunk_count"] or 0),
                )
                for r in rows
            ]

    def get_document(self, doc_id: str) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            row = conn.execute(f"{self._DOC_SELECT_SQL} WHERE d.doc_id = ?", (doc_id,)).fetchone()
            if not row:
                return None
            counts_map = self._get_chunk_counts(conn)
            return self._row_to_doc(row, counts_map.get(doc_id, {}))

    def find_document_by_so_hieu(self, so_hieu: str) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            row = conn.execute(
                f"{self._DOC_SELECT_SQL} WHERE d.so_hieu = ?", (so_hieu,)
            ).fetchone()
            if not row:
                return None
            counts_map = self._get_chunk_counts(conn)
            return self._row_to_doc(row, counts_map.get(row["doc_id"], {}))

    def update_document_status(
        self, doc_id: str, trang_thai: TrangThaiHieuLuc, van_ban_thay_the: str = ""
    ) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            replaced_by_id = self._resolve_replacement_doc_id(conn, van_ban_thay_the, doc_id)
            cur = conn.execute(
                "UPDATE documents SET trang_thai = ?, replaced_by_doc_id = ? WHERE doc_id = ?",
                (trang_thai, replaced_by_id, doc_id),
            )
            if cur.rowcount == 0:
                return None
        return self.get_document(doc_id)

    def delete_document(self, doc_id: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            return cur.rowcount > 0

    def list_chunks(
        self,
        doc_id: Optional[str] = None,
        strategy: Optional[str] = None,
        only_effective: bool = False,
    ) -> list[ChunkItem]:
        clauses: list[str] = []
        params: list[str] = []
        if doc_id:
            clauses.append("c.doc_id = ?")
            params.append(doc_id)
        if strategy:
            clauses.append("c.strategy = ?")
            params.append(strategy)
        if only_effective:
            clauses.append("d.trang_thai = ?")
            params.append("con_hieu_luc")

        sql = """
            SELECT
                c.chunk_id, c.doc_id, c.strategy, c.chuong, c.dieu, c.khoan,
                c.is_table, c.chunk_index, c.content,
                d.so_hieu, d.ten_van_ban, d.linh_vuc, d.trang_thai, d.source_url
            FROM chunks c
            INNER JOIN documents d ON c.doc_id = d.doc_id
        """
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY c.doc_id, c.strategy, c.chunk_index"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                ChunkItem(
                    chunk_id=r["chunk_id"],
                    doc_id=r["doc_id"],
                    strategy=r["strategy"],
                    so_hieu=r["so_hieu"],
                    ten_van_ban=r["ten_van_ban"],
                    linh_vuc=r["linh_vuc"] or DEFAULT_DOMAIN_ID,
                    chuong=r["chuong"],
                    dieu=r["dieu"],
                    khoan=r["khoan"],
                    trang_thai=r["trang_thai"],
                    source_url=r["source_url"],
                    is_table=bool(r["is_table"]),
                    chunk_index=int(r["chunk_index"]),
                    content=r["content"],
                )
                for r in rows
            ]

    def log_chat(
        self,
        query: str,
        mode: str,
        refused: bool,
        used_crag: bool,
        sub_queries: list[str],
        answer: str,
        latency_ms: float,
    ) -> None:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO chat_logs (
                    query, mode, refused, used_crag, answer, latency_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    query,
                    mode,
                    1 if refused else 0,
                    1 if used_crag else 0,
                    answer,
                    round(latency_ms, 2),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
            log_id = cur.lastrowid
            if log_id is not None and sub_queries:
                conn.executemany(
                    """
                    INSERT INTO chat_log_sub_queries (log_id, seq_order, sub_query)
                    VALUES (?, ?, ?)
                    """,
                    [(log_id, idx, sq) for idx, sq in enumerate(sub_queries, start=1)],
                )

    def record_sync_run(
        self,
        *,
        trigger: str,
        status: str,
        checked_at: str,
        added_count: int,
        skipped_count: int,
        failed_count: int,
        summary: str,
        details_json: str = "{}",
    ) -> SyncRunInfo:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO sync_logs (
                    trigger, status, checked_at, added_count, skipped_count, failed_count, summary, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    trigger,
                    status,
                    checked_at,
                    added_count,
                    skipped_count,
                    failed_count,
                    summary,
                    details_json,
                ),
            )
            sync_id = int(cur.lastrowid or 0)
        return SyncRunInfo(
            sync_id=sync_id,
            trigger=trigger,
            status=status,
            checked_at=checked_at,
            added_count=added_count,
            skipped_count=skipped_count,
            failed_count=failed_count,
            summary=summary,
            details_json=details_json,
        )

    def list_sync_runs(self, limit: int = 10) -> list[SyncRunInfo]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT sync_id, trigger, status, checked_at, added_count, skipped_count, failed_count, summary, details_json
                FROM sync_logs
                ORDER BY sync_id DESC
                LIMIT ?
                """,
                (max(1, min(limit, 50)),),
            ).fetchall()
            return [
                SyncRunInfo(
                    sync_id=int(r["sync_id"]),
                    trigger=str(r["trigger"]),
                    status=str(r["status"]),
                    checked_at=str(r["checked_at"]),
                    added_count=int(r["added_count"]),
                    skipped_count=int(r["skipped_count"]),
                    failed_count=int(r["failed_count"]),
                    summary=str(r["summary"]),
                    details_json=str(r["details_json"]),
                )
                for r in rows
            ]
