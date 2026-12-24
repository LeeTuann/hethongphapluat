import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from app.schemas import ChunkItem, DocumentCreateMeta, DocumentInfo, TrangThaiHieuLuc


class MetadataStore:
    """Lưu trữ văn bản pháp luật, chunks và lịch sử truy vấn bằng SQLite."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    so_hieu TEXT NOT NULL,
                    ten_van_ban TEXT NOT NULL,
                    loai_van_ban TEXT NOT NULL DEFAULT 'Nghị định',
                    linh_vuc TEXT NOT NULL DEFAULT 'giao_thong',
                    ngay_ban_hanh TEXT NOT NULL DEFAULT '',
                    ngay_hieu_luc TEXT NOT NULL DEFAULT '',
                    trang_thai TEXT NOT NULL DEFAULT 'con_hieu_luc',
                    van_ban_thay_the TEXT NOT NULL DEFAULT '',
                    source_url TEXT NOT NULL DEFAULT '',
                    filename TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    so_hieu TEXT NOT NULL,
                    ten_van_ban TEXT NOT NULL,
                    chuong TEXT NOT NULL DEFAULT '',
                    dieu TEXT NOT NULL DEFAULT '',
                    khoan TEXT NOT NULL DEFAULT '',
                    trang_thai TEXT NOT NULL DEFAULT 'con_hieu_luc',
                    source_url TEXT NOT NULL DEFAULT '',
                    is_table INTEGER NOT NULL DEFAULT 0,
                    chunk_index INTEGER NOT NULL DEFAULT 0,
                    content TEXT NOT NULL,
                    FOREIGN KEY (doc_id) REFERENCES documents (doc_id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_chunks_doc_strategy
                ON chunks (doc_id, strategy);

                CREATE INDEX IF NOT EXISTS idx_chunks_strategy_status
                ON chunks (strategy, trang_thai);

                CREATE TABLE IF NOT EXISTS chat_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    refused INTEGER NOT NULL DEFAULT 0,
                    used_crag INTEGER NOT NULL DEFAULT 0,
                    sub_queries_json TEXT NOT NULL DEFAULT '[]',
                    answer TEXT NOT NULL,
                    latency_ms REAL NOT NULL DEFAULT 0.0,
                    created_at TEXT NOT NULL
                );
                """
            )

    def upsert_document(self, doc_id: str, filename: str, meta: DocumentCreateMeta) -> DocumentInfo:
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents (
                    doc_id, so_hieu, ten_van_ban, loai_van_ban, linh_vuc,
                    ngay_ban_hanh, ngay_hieu_luc, trang_thai, van_ban_thay_the,
                    source_url, filename, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(doc_id) DO UPDATE SET
                    so_hieu = excluded.so_hieu,
                    ten_van_ban = excluded.ten_van_ban,
                    loai_van_ban = excluded.loai_van_ban,
                    linh_vuc = excluded.linh_vuc,
                    ngay_ban_hanh = excluded.ngay_ban_hanh,
                    ngay_hieu_luc = excluded.ngay_hieu_luc,
                    trang_thai = excluded.trang_thai,
                    van_ban_thay_the = excluded.van_ban_thay_the,
                    source_url = excluded.source_url,
                    filename = excluded.filename
                """,
                (
                    doc_id,
                    meta.so_hieu,
                    meta.ten_van_ban,
                    meta.loai_van_ban,
                    meta.linh_vuc,
                    meta.ngay_ban_hanh,
                    meta.ngay_hieu_luc,
                    meta.trang_thai,
                    meta.van_ban_thay_the,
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
                    chunk_id, doc_id, strategy, so_hieu, ten_van_ban,
                    chuong, dieu, khoan, trang_thai, source_url,
                    is_table, chunk_index, content
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        c.chunk_id,
                        c.doc_id,
                        c.strategy,
                        c.so_hieu,
                        c.ten_van_ban,
                        c.chuong,
                        c.dieu,
                        c.khoan,
                        c.trang_thai,
                        c.source_url,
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
            van_ban_thay_the=row["van_ban_thay_the"],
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

    def list_documents(self) -> list[DocumentInfo]:
        with self._connect() as conn:
            counts_map = self._get_chunk_counts(conn)
            rows = conn.execute("SELECT * FROM documents ORDER BY created_at DESC").fetchall()
            return [self._row_to_doc(r, counts_map.get(r["doc_id"], {})) for r in rows]

    def get_document(self, doc_id: str) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
            if not row:
                return None
            counts_map = self._get_chunk_counts(conn)
            return self._row_to_doc(row, counts_map.get(doc_id, {}))

    def find_document_by_so_hieu(self, so_hieu: str) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM documents WHERE so_hieu = ?", (so_hieu,)).fetchone()
            if not row:
                return None
            counts_map = self._get_chunk_counts(conn)
            return self._row_to_doc(row, counts_map.get(row["doc_id"], {}))

    def update_document_status(
        self, doc_id: str, trang_thai: TrangThaiHieuLuc, van_ban_thay_the: str = ""
    ) -> Optional[DocumentInfo]:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE documents SET trang_thai = ?, van_ban_thay_the = ? WHERE doc_id = ?",
                (trang_thai, van_ban_thay_the, doc_id),
            )
            if cur.rowcount == 0:
                return None
            conn.execute(
                "UPDATE chunks SET trang_thai = ? WHERE doc_id = ?",
                (trang_thai, doc_id),
            )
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
            clauses.append("doc_id = ?")
            params.append(doc_id)
        if strategy:
            clauses.append("strategy = ?")
            params.append(strategy)
        if only_effective:
            clauses.append("trang_thai = ?")
            params.append("con_hieu_luc")

        sql = "SELECT * FROM chunks"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY doc_id, strategy, chunk_index"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [
                ChunkItem(
                    chunk_id=r["chunk_id"],
                    doc_id=r["doc_id"],
                    strategy=r["strategy"],
                    so_hieu=r["so_hieu"],
                    ten_van_ban=r["ten_van_ban"],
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
            conn.execute(
                """
                INSERT INTO chat_logs (
                    query, mode, refused, used_crag, sub_queries_json, answer, latency_ms, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    query,
                    mode,
                    1 if refused else 0,
                    1 if used_crag else 0,
                    json.dumps(sub_queries, ensure_ascii=False),
                    answer,
                    round(latency_ms, 2),
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
