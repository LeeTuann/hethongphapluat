import asyncio
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.db.store import MetadataStore
from app.main import create_app
from app.rag.chunker import legal_structure_chunk
from app.rag.pipeline import LegalRAGPipeline
from app.schemas import ChatRequest, DocumentCreateMeta


def _make_pipeline(tmp_path: Path) -> LegalRAGPipeline:
    settings = Settings(
        sqlite_path=str(tmp_path / "test.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)
    pipeline.seed_sample_documents()
    return pipeline


def test_structure_chunking_preserves_hierarchy_and_table():
    raw = (
        "Chương II\nXỬ PHẠT\n\n"
        "Điều 7. Hành vi vượt đèn đỏ\n"
        "1. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.\n\n"
        "| Hành vi | Mức phạt |\n"
        "| --- | --- |\n"
        "| Vượt đèn đỏ | 4-6 triệu |\n"
    )
    meta = DocumentCreateMeta(
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định mẫu",
        trang_thai="con_hieu_luc",
        source_url="https://vbpl.vn",
    )
    chunks = legal_structure_chunk(raw, "doc1", meta)
    assert len(chunks) == 1
    assert chunks[0].dieu == "Điều 7"
    assert chunks[0].is_table is True
    assert "[168/2024/NĐ-CP | Chương II - XỬ PHẠT | Điều 7" in chunks[0].content


def test_effective_status_filter_excludes_expired_decree(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Mức phạt vượt đèn đỏ xe máy hiện hành là bao nhiêu?",
                mode="hybrid",
                only_effective=True,
                top_k=5,
            )
        )
    )
    assert resp.refused is False
    assert resp.citations
    assert all(c.so_hieu != "100/2019/NĐ-CP" for c in resp.citations)
    assert any(c.so_hieu == "168/2024/NĐ-CP" and c.dieu == "Điều 7" for c in resp.citations)


def test_multi_aspect_scenario_decomposes_and_covers_multiple_articles(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    query = (
        "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra "
        "0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?"
    )
    resp = asyncio.run(pipeline.answer(ChatRequest(query=query, mode="hybrid", top_k=5)))
    assert resp.is_scenario is True
    assert len(resp.sub_queries) >= 2
    articles = {c.dieu for c in resp.citations}
    assert "Điều 7" in articles
    assert "Điều 18" in articles
    assert "Điều 48" in articles


def test_out_of_scope_query_is_refused(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng quy định thế nào?",
                mode="hybrid",
                top_k=5,
            )
        )
    )
    assert resp.refused is True
    assert resp.citations == []


def test_fastapi_endpoints_end_to_end():
    app = create_app()
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        seeded = client.post("/api/documents/seed-sample")
        assert seeded.status_code == 200
        assert len(seeded.json()) >= 2

        chat_res = client.post(
            "/api/chat",
            json={
                "query": "Giấy phép lái xe có bao nhiêu điểm trong một năm?",
                "mode": "hybrid",
                "only_effective": True,
                "top_k": 5,
            },
        )
        assert chat_res.status_code == 200
        assert chat_res.json()["refused"] is False

        cmp_res = client.post(
            "/api/compare",
            json={
                "query": "Đi xe máy vượt đèn đỏ và quên mang bằng lái bị phạt thế nào?",
                "only_effective": True,
                "top_k": 5,
            },
        )
        assert cmp_res.status_code == 200
        body = cmp_res.json()
        assert body["naive"]["mode"] == "naive"
        assert body["hybrid"]["mode"] == "hybrid"


def test_sqlite_schema_conforms_to_3nf(tmp_path: Path):
    import sqlite3

    pipeline = _make_pipeline(tmp_path)
    store = pipeline.store

    # 1. Xác nhận bảng chunks không lặp cột của documents (3NF) và chat_logs không chứa JSON đa trị (1NF)
    conn = sqlite3.connect(str(store.db_path))
    conn.row_factory = sqlite3.Row
    try:
        chunk_cols = {r["name"] for r in conn.execute("PRAGMA table_info(chunks)").fetchall()}
        for forbidden in ("so_hieu", "ten_van_ban", "trang_thai", "source_url"):
            assert forbidden not in chunk_cols

        chat_cols = {r["name"] for r in conn.execute("PRAGMA table_info(chat_logs)").fetchall()}
        assert "sub_queries_json" not in chat_cols

        # 2. Xác nhận FK tự tham chiếu replaced_by_doc_id (100/2019 -> 168/2024)
        doc_new = store.find_document_by_so_hieu("168/2024/NĐ-CP")
        doc_old = store.find_document_by_so_hieu("100/2019/NĐ-CP")
        assert doc_new is not None and doc_old is not None
        assert doc_old.van_ban_thay_the == "168/2024/NĐ-CP"

        row_old = conn.execute(
            "SELECT replaced_by_doc_id FROM documents WHERE doc_id = ?", (doc_old.doc_id,)
        ).fetchone()
        assert row_old["replaced_by_doc_id"] == doc_new.doc_id

        # 3. Chạy tình huống đa hành vi -> xác nhận chat_log_sub_queries lưu từng dòng nguyên tố
        asyncio.run(
            pipeline.answer(
                ChatRequest(
                    query="Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và có nồng độ cồn thì bị phạt sao?",
                    mode="hybrid",
                    top_k=5,
                ),
                log=True,
            )
        )
        sub_rows = conn.execute(
            "SELECT seq_order, sub_query FROM chat_log_sub_queries ORDER BY seq_order"
        ).fetchall()
        assert len(sub_rows) >= 2
    finally:
        conn.close()

    # 4. Đổi trạng thái văn bản -> JOIN tự động phản ánh ngay khi list_chunks(only_effective=True)
    updated = pipeline.update_status(doc_new.doc_id, "het_hieu_luc")
    assert updated is not None and updated.trang_thai == "het_hieu_luc"
    effective_chunks = store.list_chunks(doc_id=doc_new.doc_id, only_effective=True)
    assert effective_chunks == []


def test_embedding_cache_skips_recompute_on_reload(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    calls: list[int] = []
    orig_embed = pipeline.embedder.embed_texts

    def spy_embed(texts: list[str]) -> list[list[float]]:
        calls.append(len(texts))
        return orig_embed(texts)

    pipeline.embedder.embed_texts = spy_embed  # type: ignore[method-assign]
    pipeline.reload_index()
    assert calls == []


def test_batch_embedding_for_subqueries(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    calls: list[int] = []
    orig_embed = pipeline.embedder.embed_texts

    def spy_embed(texts: list[str]) -> list[list[float]]:
        calls.append(len(texts))
        return orig_embed(texts)

    pipeline.embedder.embed_texts = spy_embed  # type: ignore[method-assign]
    query = (
        "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra "
        "0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?"
    )
    resp = asyncio.run(pipeline.answer(ChatRequest(query=query, mode="hybrid", top_k=5), log=False))
    assert resp.is_scenario is True
    assert len(resp.sub_queries) >= 2
    assert len(calls) == 1
    assert calls[0] == len(resp.sub_queries)


def test_admin_auth_and_upload_edge_cases(tmp_path: Path):
    app = create_app()
    with TestClient(app) as client:
        pipeline = app.state.pipeline
        orig_key = pipeline.settings.admin_api_key
        orig_max = pipeline.settings.max_upload_mb
        orig_db = pipeline.store.db_path
        try:
            pipeline.settings.admin_api_key = "secret-admin-key"
            pipeline.settings.max_upload_mb = 1
            pipeline.store.db_path = tmp_path / "auth_test.db"
            pipeline.store._init_schema()
            pipeline.reload_index()

            # 401 khi thiếu hoặc sai X-Admin-Key
            r_no_key = client.post("/api/documents/seed-sample")
            assert r_no_key.status_code == 401

            r_bad_key = client.post(
                "/api/documents/seed-sample",
                headers={"X-Admin-Key": "wrong-key"},
            )
            assert r_bad_key.status_code == 401

            headers = {"X-Admin-Key": "secret-admin-key"}
            r_ok = client.post("/api/documents/seed-sample", headers=headers)
            assert r_ok.status_code == 200

            # 400 E-legal-rag-003 khi file rỗng
            r_empty = client.post(
                "/api/documents/upload",
                headers=headers,
                data={"so_hieu": "99/2025/NĐ-CP", "ten_van_ban": "Văn bản rỗng"},
                files={"file": ("empty.txt", b"", "text/plain")},
            )
            assert r_empty.status_code == 400
            assert "E-legal-rag-003" in r_empty.json()["detail"]

            # 413 khi file vượt quá max_upload_mb (1 MB)
            big_bytes = b"a" * (1024 * 1024 + 10)
            r_big = client.post(
                "/api/documents/upload",
                headers=headers,
                data={"so_hieu": "98/2025/NĐ-CP", "ten_van_ban": "Văn bản lớn"},
                files={"file": ("big.txt", big_bytes, "text/plain")},
            )
            assert r_big.status_code == 413

            # 409 khi upload tên file khác nhưng trùng so_hieu (UNIQUE)
            r_dup = client.post(
                "/api/documents/upload",
                headers=headers,
                data={"so_hieu": "168/2024/NĐ-CP", "ten_van_ban": "Bản trùng số hiệu"},
                files={
                    "file": (
                        "other_name.txt",
                        "Điều 1. Nội dung thử nghiệm dài hơn một chút để hợp lệ.".encode("utf-8"),
                        "text/plain",
                    )
                },
            )
            assert r_dup.status_code == 409
        finally:
            pipeline.settings.admin_api_key = orig_key
            pipeline.settings.max_upload_mb = orig_max
            pipeline.store.db_path = orig_db


def test_chunker_muc_and_supplementary_penalty_attachment():
    raw = (
        "Chương II\nXỬ PHẠT VI PHẠM\n\n"
        "Mục 1\nVI PHẠM QUY TẮC GIAO THÔNG\n\n"
        "Điều 7. Xử phạt người điều khiển xe mô tô\n"
        "1. Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng đối với hành vi không chấp hành hiệu lệnh của đèn tín hiệu giao thông "
        "hoặc đi ngược chiều của đường một chiều gây mất trật tự an toàn giao thông đường bộ.\n"
        "2. Phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng đối với hành vi điều khiển xe trên đường mà trong máu hoặc hơi thở "
        "có nồng độ cồn vượt quá 0,25 miligam đến 0,4 miligam/1 lít khí thở.\n"
        "3. Phạt tiền từ 8.000.000 đồng đến 10.000.000 đồng đối với hành vi điều khiển xe trên đường mà trong máu hoặc hơi thở "
        "có nồng độ cồn vượt quá 0,4 miligam/1 lít khí thở.\n"
        "10. Ngoài việc bị phạt tiền, người thực hiện hành vi vi phạm còn bị áp dụng hình thức xử phạt bổ sung và trừ điểm giấy phép lái xe:\n"
        "a) Thực hiện hành vi quy định tại khoản 1 Điều này bị trừ 04 điểm giấy phép lái xe.\n"
        "b) Thực hiện hành vi quy định tại khoản 2 Điều này bị trừ 10 điểm giấy phép lái xe.\n"
        "c) Thực hiện hành vi quy định tại khoản 3 Điều này bị tước quyền sử dụng giấy phép lái xe từ 22 tháng đến 24 tháng.\n"
    )
    meta = DocumentCreateMeta(
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định mẫu",
        trang_thai="con_hieu_luc",
        source_url="https://vbpl.vn",
    )
    chunks = legal_structure_chunk(raw, "doc_supp", meta, max_chars=500)
    k1 = next(c for c in chunks if c.khoan == "Khoản 1")
    k2 = next(c for c in chunks if c.khoan == "Khoản 2")
    assert "Mục 1 - VI PHẠM QUY TẮC GIAO THÔNG" in k1.chuong
    assert "trừ 04 điểm giấy phép lái xe" in k1.content
    assert "trừ 10 điểm giấy phép lái xe" in k2.content


def test_retry_recovers_from_transient_429():
    from app.rag.retry import call_with_retry

    state = {"attempts": 0}

    def flaky() -> str:
        state["attempts"] += 1
        if state["attempts"] < 3:
            raise RuntimeError("429 RESOURCE_EXHAUSTED: rate limit exceeded")
        return "ok"

    result = call_with_retry(flaky, max_retries=3, base_delay=0.01, label="test_flaky")
    assert result == "ok"
    assert state["attempts"] == 3
