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
        tavily_api_key="",
        serper_api_key="",
        brave_search_api_key="",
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


def test_fastapi_endpoints_end_to_end(tmp_path: Path, monkeypatch):
    import app.main as main_mod

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "api_e2e.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)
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
        for forbidden in ("so_hieu", "ten_van_ban", "linh_vuc", "trang_thai", "source_url"):
            assert forbidden not in chunk_cols

        domain_rows = conn.execute("SELECT domain_id FROM legal_domains").fetchall()
        assert len(domain_rows) == 6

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


def test_admin_auth_and_upload_edge_cases(tmp_path: Path, monkeypatch):
    import app.main as main_mod

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "auth_test.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
        admin_api_key="secret-admin-key",
        max_upload_mb=1,
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)
    app = create_app()
    with TestClient(app) as client:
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


def test_url_importer_allowlist_blocks_untrusted_and_ssrf_urls():
    import pytest
    from app.rag.url_importer import validate_official_legal_url

    # Hợp lệ: cổng thông tin pháp luật chính thống của Nhà nước
    assert validate_official_legal_url("https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-168-2024-nd-cp-43733.htm")
    assert validate_official_legal_url("https://vanban.chinhphu.vn/?pageid=27160&docid=212167")
    assert validate_official_legal_url("https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/9/36-2024-qh15.pdf")
    assert validate_official_legal_url("https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=1")

    # Bị chặn: thương mại, SSRF IP, scheme sai
    for bad in (
        "https://thuvienphapluat.vn/van-ban/giao-thong/nghi-dinh-168.aspx",
        "https://luatvietnam.vn/giao-thong/nghi-dinh-168.html",
        "http://127.0.0.1:8000/api/health",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1/internal.pdf",
        "ftp://vbpl.vn/file.pdf",
        "https://vbpl.vn.evil.com/phish",
    ):
        with pytest.raises(ValueError, match="BR-legal-rag-007"):
            validate_official_legal_url(bad)


def test_url_importer_parses_official_html_with_table_and_metadata(tmp_path: Path, monkeypatch):
    import app.rag.url_importer as url_importer

    sample_html = """
    <html>
      <head><title>Nghị định số 99/2025/NĐ-CP thử nghiệm | Cổng TTĐT</title></head>
      <body>
        <span class="child-value">99/2025/NĐ-CP</span>
        <h1 class="title">Ban hành: 01/02/2025 - Hiệu lực: 15/03/2025 Nghị định số 99/2025/NĐ-CP về quy định mẫu thử nghiệm giao thông</h1>
        <div class="toanvancontent">
          <p>Chương I</p>
          <p>QUY ĐỊNH CHUNG</p>
          <p>Điều 1. Phạm vi điều chỉnh</p>
          <p>1. Nghị định này quy định mẫu thử nghiệm về trật tự, an toàn giao thông đường bộ nhằm kiểm thử bộ phân tích HTML chính thống có giữ nguyên cấu trúc Chương, Điều, Khoản và bảng biểu mức phạt.</p>
          <p>Điều 2. Mức phạt hành vi vi phạm quy tắc giao thông đường bộ</p>
          <p>1. Người điều khiển xe mô tô, xe gắn máy không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị xử phạt hành chính theo mức quy định trong bảng tổng hợp chi tiết dưới đây để đảm bảo tính răn đe.</p>
          <table>
            <tr><th>Hành vi vi phạm</th><th>Mức phạt tiền</th></tr>
            <tr><td>Không chấp hành tín hiệu đèn giao thông</td><td>4.000.000 - 6.000.000 đồng</td></tr>
          </table>
          <p>2. Trường hợp tái phạm nhiều lần hoặc gây tai nạn giao thông nghiêm trọng sẽ áp dụng mức phạt bổ sung và trừ điểm giấy phép lái xe theo đúng quy định hiện hành của pháp luật Việt Nam.</p>
        </div>
      </body>
    </html>
    """.encode("utf-8")

    class FakeStreamResponse:
        status_code = 200
        headers = {"content-type": "text/html; charset=utf-8"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_bytes(self):
            yield sample_html

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def stream(self, method: str, url: str):
            assert method == "GET"
            return FakeStreamResponse()

    import app.main as main_mod

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "url_import.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)
    monkeypatch.setattr(url_importer, "_create_http_client", lambda: FakeClient())

    app = create_app()
    with TestClient(app) as client:
        # Domain không nằm trong allowlist bị từ chối HTTP 400
        r_bad = client.post(
            "/api/documents/import-url",
            json={"url": "https://thuvienphapluat.vn/van-ban/abc.aspx"},
        )
        assert r_bad.status_code == 400
        assert "BR-legal-rag-007" in r_bad.json()["detail"]

        # HTML chính thống tự bóc so_hieu, ten_van_ban, ngày ban hành/hiệu lực & bảng Markdown
        r_ok = client.post(
            "/api/documents/import-url",
            json={
                "url": "https://vbpl.vn/TW/Pages/vbpq-toanvan.aspx?ItemID=999999",
                "replace_existing": True,
            },
        )
        assert r_ok.status_code == 200
        doc = r_ok.json()
        assert doc["so_hieu"] == "99/2025/NĐ-CP"
        assert doc["ngay_ban_hanh"] == "2025-02-01"
        assert doc["ngay_hieu_luc"] == "2025-03-15"
        assert doc["structure_chunk_count"] >= 2

        chunks = client.get(f"/api/documents/{doc['doc_id']}/chunks?strategy=structure").json()
        assert any(c["is_table"] and "| Hành vi vi phạm | Mức phạt tiền |" in c["content"] for c in chunks)


def test_official_corpus_files_exist_and_chunk_cleanly():
    import json
    import re
    from app.config import PROJECT_ROOT

    corpus_dir = PROJECT_ROOT / "data" / "raw" / "corpus"
    manifest_path = corpus_dir / "manifest.json"
    assert manifest_path.exists()
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(entries) == 5

    so_hieu_set = {e["so_hieu"] for e in entries}
    assert {
        "36/2024/QH15",
        "168/2024/NĐ-CP",
        "238/2026/NĐ-CP",
        "151/2024/NĐ-CP",
        "100/2019/NĐ-CP",
    } == so_hieu_set

    expected_dieu_counts = {
        "36/2024/QH15": 89,
        "168/2024/NĐ-CP": 55,
        "238/2026/NĐ-CP": 21,
        "151/2024/NĐ-CP": 39,
        "100/2019/NĐ-CP": 86,
    }

    for entry in entries:
        fpath = corpus_dir / entry["filename"]
        assert fpath.exists()
        text = fpath.read_text(encoding="utf-8")
        assert len(text) > 20_000
        # Header Công báo có số trang thay đổi đã được lọc sạch
        assert re.search(r"(?im)^\s*(?:\d+\s+)?CÔNG\s+BÁO\s*/\s*Số\s+", text) is None
        meta = DocumentCreateMeta(
            so_hieu=entry["so_hieu"],
            ten_van_ban=entry["ten_van_ban"],
            loai_van_ban=entry["loai_van_ban"],
            linh_vuc=entry["linh_vuc"],
            trang_thai=entry["trang_thai"],
            source_url=entry["source_url"],
        )
        chunks = legal_structure_chunk(text, f"doc_{entry['filename']}", meta)
        unique_dieu = {c.dieu for c in chunks if c.dieu}
        expected = expected_dieu_counts[entry["so_hieu"]]
        assert len(unique_dieu) == expected, (
            f"{entry['so_hieu']} tách được {len(unique_dieu)} Điều (kỳ vọng {expected}): {sorted(unique_dieu)}"
        )
        if entry["so_hieu"] == "168/2024/NĐ-CP":
            assert "Điều 125" not in unique_dieu


def test_chunker_ignores_wrapped_inline_article_and_chapter_references():
    raw = (
        "Chương II\n"
        "THẨM QUYỀN, THỦ TỤC XỬ PHẠT\n"
        "TRONG LĨNH VỰC GIAO THÔNG ĐƯỜNG BỘ\n\n"
        "Điều 48. Tạm giữ phương tiện, giấy tờ có liên quan\n"
        "1. Theo quy định tại khoản 1, khoản 2\n"
        "Điều 125 của Luật Xử lý vi phạm hành chính, người có thẩm quyền được tạm giữ xe.\n"
        "2. Áp dụng đối với các hành vi quy định tại Điều 68, Điều 69,\n"
        "Điều 73.\n"
        "3. Người có thẩm quyền quy định tại Mục 1\n"
        "Chương III của Nghị định này có trách nhiệm thi hành.\n"
        "Điều 49. Hiệu lực thi hành\n"
        "1. Nghị định này có hiệu lực từ ngày 01/01/2025.\n"
    )
    meta = DocumentCreateMeta(
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định mẫu kiểm thử",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn",
    )
    chunks = legal_structure_chunk(raw, "doc_wrap_test", meta)
    unique_dieu = {c.dieu for c in chunks if c.dieu}
    assert unique_dieu == {"Điều 48", "Điều 49"}
    assert "Điều 125" not in unique_dieu
    assert "Điều 73" not in unique_dieu

    d48 = next(c for c in chunks if c.dieu == "Điều 48")
    assert d48.chuong == "Chương II - THẨM QUYỀN, THỦ TỤC XỬ PHẠT TRONG LĨNH VỰC GIAO THÔNG ĐƯỜNG BỘ"
    assert "Điều 125 của Luật Xử lý vi phạm hành chính" in d48.content
    assert "Điều 73." in d48.content
    assert "Chương III của Nghị định này" in d48.content

    d49 = next(c for c in chunks if c.dieu == "Điều 49")
    assert d49.chuong == "Chương II - THẨM QUYỀN, THỦ TỤC XỬ PHẠT TRONG LĨNH VỰC GIAO THÔNG ĐƯỜNG BỘ"


def test_local_onnx_embedding_produces_normalized_semantic_vectors():
    import numpy as np
    from app.rag.embeddings import EmbeddingService

    svc = EmbeddingService(
        Settings(
            embedding_provider="local_onnx",
            local_embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        )
    )
    assert svc.provider == "local_onnx"
    assert svc.dim == 384

    vecs = svc.embed_texts(
        [
            "Tôi đi xe máy vượt đèn đỏ bị phạt bao nhiêu tiền?",
            "Người điều khiển xe mô tô không chấp hành hiệu lệnh của đèn tín hiệu giao thông bị phạt tiền.",
            "Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng.",
        ]
    )
    arr = [np.asarray(v, dtype=np.float32) for v in vecs]
    for v in arr:
        assert v.shape == (384,)
        assert abs(float(np.linalg.norm(v)) - 1.0) < 1e-4

    sim_same = float(np.dot(arr[0], arr[1]))
    sim_diff = float(np.dot(arr[0], arr[2]))
    assert sim_same > sim_diff, f"Kỳ vọng câu cùng nghĩa ({sim_same:.4f}) > khác lĩnh vực ({sim_diff:.4f})"


def test_llm_fallback_chain_switches_to_groq_and_ollama_on_429(monkeypatch):
    import app.rag.llm as llm_mod
    from app.rag.llm import LLMService
    from app.schemas import Citation

    citation = Citation(
        index=1,
        chunk_id="c1",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định 168",
        dieu="Điều 7",
        khoan="Khoản 1",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn",
        excerpt="Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.",
        score=0.9,
    )

    class FailingGeminiModels:
        def generate_content(self, **kwargs):
            raise RuntimeError("429 RESOURCE_EXHAUSTED: quota exceeded")

    class FailingGeminiClient:
        models = FailingGeminiModels()

    # 1. Gemini lỗi 429 -> tự động chuyển sang Groq
    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="",
        groq_api_key="fake-groq-key",
        openrouter_api_key="",
        llm_fallback_order="groq,openrouter,ollama,mock",
        api_retry_base_delay=0.0,
    )
    svc = LLMService(settings)
    svc._gemini_clients = [FailingGeminiClient()]
    monkeypatch.setattr(llm_mod, "_call_openai_compatible", lambda *a, **kw: "Trả lời từ Groq [Nguồn 1].")
    text, used = svc.generate_answer_with_meta("Vượt đèn đỏ phạt bao nhiêu?", [citation], [])
    assert "Groq" in text
    assert used == "groq (fallback)"

    # 2. Groq cũng lỗi -> tự động chuyển sang Ollama local
    def fail_openai(*args, **kwargs):
        raise RuntimeError("503 service unavailable")

    monkeypatch.setattr(llm_mod, "_call_openai_compatible", fail_openai)
    monkeypatch.setattr(llm_mod, "_call_ollama", lambda *a, **kw: "Trả lời từ Ollama local [Nguồn 1].")
    text2, used2 = svc.generate_answer_with_meta("Vượt đèn đỏ phạt bao nhiêu?", [citation], [])
    assert "Ollama" in text2
    assert used2 == "ollama (fallback)"

    # 3. Ollama cũng không chạy -> fallback an toàn về mock
    def fail_ollama(*args, **kwargs):
        raise ConnectionError("connection refused")

    monkeypatch.setattr(llm_mod, "_call_ollama", fail_ollama)
    text3, used3 = svc.generate_answer_with_meta("Vượt đèn đỏ phạt bao nhiêu?", [citation], [])
    assert "168/2024/NĐ-CP" in text3
    assert used3 == "mock (fallback)"


def test_gemini_multi_key_rotation_recovers_on_second_key():
    from app.rag.llm import LLMService
    from app.schemas import Citation

    citation = Citation(
        index=1,
        chunk_id="c1",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định 168",
        dieu="Điều 7",
        khoan="Khoản 1",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn",
        excerpt="Phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng.",
        score=0.9,
    )

    class FakeResp:
        def __init__(self, txt: str) -> None:
            self.text = txt

    class FakeModels:
        def __init__(self, should_fail: bool) -> None:
            self.should_fail = should_fail

        def generate_content(self, **kwargs):
            if self.should_fail:
                raise RuntimeError("429 RESOURCE_EXHAUSTED: key 1 depleted")
            return FakeResp("Trả lời từ Gemini key 2 [Nguồn 1].")

    class FakeClient:
        def __init__(self, should_fail: bool) -> None:
            self.models = FakeModels(should_fail)

    settings = Settings(
        llm_provider="gemini",
        gemini_api_key="",
        gemini_api_keys="key1,key2",
        gemini_fallback_model="gemini-2.5-flash-lite",
        api_retry_base_delay=0.0,
    )
    assert settings.get_gemini_api_keys() == ["key1", "key2"]

    svc = LLMService(settings)
    svc._gemini_clients = [FakeClient(should_fail=True), FakeClient(should_fail=False)]
    text, used = svc.generate_answer_with_meta("Vượt đèn đỏ phạt bao nhiêu?", [citation], [])
    assert "key 2" in text
    assert used == "gemini"
    assert svc._active_gemini_idx == 1


def test_query_analyzer_skips_llm_when_decompose_disabled():
    from app.rag.query_analyzer import QueryAnalyzer

    called = {"count": 0}

    class ForbiddenModels:
        def generate_content(self, **kwargs):
            called["count"] += 1
            raise AssertionError("Không được gọi Gemini LLM khi QUERY_DECOMPOSE_USE_LLM=false")

    class ForbiddenClient:
        models = ForbiddenModels()

    analyzer = QueryAnalyzer(Settings(llm_provider="gemini", query_decompose_use_llm=False))
    analyzer._clients = [ForbiddenClient()]
    is_scenario, sub_queries = analyzer.analyze(
        "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và uống rượu lái xe thì bị phạt thế nào?"
    )
    assert called["count"] == 0
    assert is_scenario is True
    assert len(sub_queries) >= 2


def test_six_legal_domains_api_and_catalog(tmp_path: Path, monkeypatch):
    import app.main as main_mod
    from app.rag.url_importer import validate_official_legal_url

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "catalog_test.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)
    app = create_app()
    with TestClient(app) as client:
        doms = client.get("/api/documents/domains")
        assert doms.status_code == 200
        dom_list = doms.json()
        assert len(dom_list) == 6
        expected_ids = {
            "dan_su",
            "hinh_su",
            "hanh_chinh",
            "kinh_te_lao_dong",
            "dat_dai_moi_truong",
            "giao_thong",
        }
        assert {d["domain_id"] for d in dom_list} == expected_ids

        cat = client.get("/api/documents/catalog")
        assert cat.status_code == 200
        items = cat.json()
        assert len(items) == 19
        assert {i["domain_id"] for i in items} == expected_ids
        catalog_so_hieu = {i["so_hieu"] for i in items}
        # Không còn các luật đã hết hiệu lực / chưa hiệu lực
        for outdated in ("61/2020/QH14", "38/2019/QH14", "40/2026/QH16"):
            assert outdated not in catalog_so_hieu
        # Có đầy đủ các bản mới nhất / VBHN đang có hiệu lực thực tế
        for latest in ("143/2025/QH15", "108/2025/QH15", "171/2026/VBHN-LQ-VPQH", "238/2026/NĐ-CP", "55/VBHN-VPQH"):
            assert latest in catalog_so_hieu
        for item in items:
            assert validate_official_legal_url(item["url"])

        # Kiểm tra nhận diện số hiệu VBHN trong url_importer
        from app.rag.url_importer import _extract_metadata_from_text

        sh1, _, loai1 = _extract_metadata_from_text("VĂN BẢN HỢP NHẤT\nSố: 171/2026/VBHN-LQ-VPQH\nLuật Xử lý vi phạm hành chính")
        sh2, _, loai2 = _extract_metadata_from_text("VĂN BẢN HỢP NHẤT\nSố: 55/VBHN-VPQH\nLuật Trật tự, an toàn giao thông đường bộ")
        assert sh1 == "171/2026/VBHN-LQ-VPQH" and loai1 == "Văn bản hợp nhất"
        assert sh2 == "55/VBHN-VPQH" and loai2 == "Văn bản hợp nhất"

        # Lọc catalog theo 1 nhóm luật
        cat_hs = client.get("/api/documents/catalog?linh_vuc=hinh_su").json()
        assert cat_hs and all(i["domain_id"] == "hinh_su" for i in cat_hs)


def test_domain_filter_isolates_retrieval_by_linh_vuc(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    meta_family = DocumentCreateMeta(
        so_hieu="52/2014/QH13",
        ten_van_ban="Luật Hôn nhân và Gia đình (mẫu)",
        loai_van_ban="Luật",
        linh_vuc="dan_su",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn/van-ban/luat-so-52-2014-qh13-6127.htm",
    )
    pipeline.ingest_text(
        "mau_hngd_52_2014.txt",
        "Chương IV\nCHẤM DỨT HÔN NHÂN\n\n"
        "Điều 56. Ly hôn theo yêu cầu của một bên\n"
        "1. Khi vợ hoặc chồng yêu cầu ly hôn đơn phương mà hòa giải tại Tòa án không thành thì Tòa án giải quyết cho ly hôn.\n",
        meta_family,
    )

    resp_family = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Thủ tục ly hôn đơn phương theo quy định pháp luật như thế nào?",
                mode="hybrid",
                linh_vuc="dan_su",
                only_effective=True,
                top_k=5,
            ),
            log=False,
        )
    )
    assert resp_family.refused is False
    assert resp_family.citations
    assert all(c.linh_vuc == "dan_su" for c in resp_family.citations)
    assert any(c.so_hieu == "52/2014/QH13" for c in resp_family.citations)

    # Khi khóa phạm vi vào nhóm Giao thông, câu hỏi ly hôn không được kéo nguồn Hôn nhân & Gia đình
    resp_traffic = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Thủ tục ly hôn đơn phương tại Tòa án?",
                mode="hybrid",
                linh_vuc="giao_thong",
                only_effective=True,
                top_k=5,
            ),
            log=False,
        )
    )
    assert all(c.linh_vuc == "giao_thong" for c in resp_traffic.citations)
    assert all(c.so_hieu != "52/2014/QH13" for c in resp_traffic.citations)


def test_url_importer_handles_extensionless_congbaocdn_pdf(monkeypatch):
    import app.rag.url_importer as url_importer

    blob_url = "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2013/11/11012/6796-1-201310031004-002"
    page_html = (
        f"<html><head><title>Hiến pháp nước Cộng hòa xã hội chủ nghĩa Việt Nam năm 2013</title></head>"
        f"<body><a href='{blob_url}'>Tải bản Công báo</a></body></html>"
    ).encode("utf-8")
    fake_pdf = b"%PDF-1.4\nfake pdf bytes"

    class FakeResp:
        def __init__(self, body: bytes, content_type: str) -> None:
            self.status_code = 200
            self.headers = {"content-type": content_type}
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def raise_for_status(self):
            return None

        def iter_bytes(self):
            yield self._body

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def stream(self, method: str, url: str):
            if "congbaocdn.chinhphu.vn" in url:
                return FakeResp(fake_pdf, "application/octet-stream")
            return FakeResp(page_html, "text/html; charset=utf-8")

    seen_filenames: list[str] = []

    def fake_extract(filename: str, data: bytes) -> str:
        seen_filenames.append(filename)
        return "HIẾN PHÁP NƯỚC CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM năm 2013\nĐiều 1. Nước Cộng hòa xã hội chủ nghĩa Việt Nam là một nước độc lập."

    monkeypatch.setattr(url_importer, "_create_http_client", lambda: FakeClient())
    monkeypatch.setattr(url_importer, "extract_text_from_bytes", fake_extract)

    doc = url_importer.fetch_official_legal_url(
        "https://congbao.chinhphu.vn/van-ban/so-hien-phap-11012/6796.htm"
    )
    assert seen_filenames and seen_filenames[0].endswith(".pdf")
    assert doc.so_hieu == "HP-2013"
    assert doc.loai_van_ban == "Hiến pháp"
    assert "Điều 1." in doc.text


def test_labor_law_scenario_refused_against_traffic_corpus_and_answered_when_loaded(
    tmp_path: Path,
):
    from app.schemas import RetrievedChunkScore

    pipeline = _make_pipeline(tmp_path)
    query = (
        'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn '
        'với chị B với lý do "không phù hợp văn hóa công ty" mà không có căn cứ đánh giá '
        'mức độ hoàn thành công việc theo quy chế, đồng thời chỉ báo trước cho chị B đúng 3 ngày.'
    )

    # 1. Kiểm tra trực tiếp điểm lexical khi local_onnx trả vector_score cao giả tạo cho Điều 1 & Điều 48 NĐ 168
    chunks_168 = pipeline.store.list_chunks(only_effective=True)
    target_articles = [c for c in chunks_168 if c.dieu in ("Điều 1", "Điều 48")]
    assert target_articles
    for chunk in target_articles:
        scored = RetrievedChunkScore(
            chunk_id=chunk.chunk_id,
            doc_id=chunk.doc_id,
            so_hieu="168/2024/NĐ-CP",
            ten_van_ban="NĐ 168/2024/NĐ-CP",
            linh_vuc="giao_thong",
            dieu=chunk.dieu,
            khoan=chunk.khoan,
            trang_thai="con_hieu_luc",
            source_url="https://vbpl.vn",
            content=chunk.content,
            vector_score=0.85,
            bm25_score=6.0,
        )
        lex_score = pipeline.reranker._lexical_score(query, scored)
        assert lex_score < pipeline.settings.rerank_confidence_threshold, (
            f"{chunk.dieu} score {lex_score} vượt ngưỡng {pipeline.settings.rerank_confidence_threshold}"
        )

    # 2. Toàn bộ pipeline phải từ chối trả lời khi kho chỉ có Luật Giao thông
    resp_refused = asyncio.run(
        pipeline.answer(
            ChatRequest(query=query, mode="hybrid", linh_vuc="", only_effective=True, top_k=5),
            log=False,
        )
    )
    assert resp_refused.refused is True
    assert resp_refused.citations == []

    # 3. Khi nạp Bộ luật Lao động (18/VBHN-VPQH), cùng câu hỏi phải trả về đúng Điều 36
    labor_meta = DocumentCreateMeta(
        so_hieu="18/VBHN-VPQH",
        ten_van_ban="Bộ luật Lao động (Văn bản hợp nhất 2026)",
        loai_van_ban="Văn bản hợp nhất",
        linh_vuc="kinh_te_lao_dong",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn",
    )
    pipeline.ingest_text(
        "mau_blld_18_vbhn.txt",
        "Chương III\nHỢP ĐỒNG LAO ĐỘNG\n\n"
        "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động của người sử dụng lao động\n"
        "1. Người sử dụng lao động có quyền đơn phương chấm dứt hợp đồng lao động khi người lao động "
        "thường xuyên không hoàn thành công việc theo hợp đồng lao động được xác định theo tiêu chí "
        "đánh giá mức độ hoàn thành công việc trong quy chế của người sử dụng lao động.\n"
        "2. Khi đơn phương chấm dứt hợp đồng lao động, người sử dụng lao động phải báo trước cho người lao động "
        "ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn.\n",
        labor_meta,
    )
    resp_answered = asyncio.run(
        pipeline.answer(
            ChatRequest(query=query, mode="hybrid", linh_vuc="", only_effective=True, top_k=5),
            log=False,
        )
    )
    assert resp_answered.refused is False
    assert any(
        c.so_hieu == "18/VBHN-VPQH" and c.dieu == "Điều 36"
        for c in resp_answered.citations
    )


def test_ungrounded_llm_answer_flips_to_refused_without_wrong_domain_citations(
    tmp_path: Path, monkeypatch
):
    from app.rag.llm import is_ungrounded_llm_answer

    ungrounded, cleaned = is_ungrounded_llm_answer(
        "Do đó, các đoạn căn cứ được cung cấp hoàn toàn không chứa thông tin hay quy định pháp luật "
        "liên quan đến việc đơn phương chấm dứt hợp đồng lao động."
    )
    assert ungrounded is True
    assert "hoàn toàn không chứa thông tin" in cleaned

    pipeline = _make_pipeline(tmp_path)
    monkeypatch.setattr(
        pipeline.llm,
        "generate_answer_with_meta",
        lambda q, c, sq: (
            "[KHÔNG_ĐỦ_CĂN_CỨ] Các văn bản được cung cấp chỉ quy định về giao thông đường bộ.",
            "gemini",
        ),
    )
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Mức phạt vượt đèn đỏ xe máy hiện hành là bao nhiêu?",
                mode="hybrid",
                only_effective=True,
                top_k=5,
            ),
            log=False,
        )
    )
    assert resp.refused is True
    assert resp.citations == []
    assert "[KHÔNG_ĐỦ_CĂN_CỨ]" not in resp.answer


def test_parser_merges_multipage_markdown_tables():
    from app.rag.parser import _merge_multipage_markdown_tables

    # Trường hợp 1: bảng trang sau lặp lại dòng header + separator giống hệt
    repeated_header_doc = (
        "Điều 7. Bảng mức phạt\n\n"
        "| Hành vi | Mức phạt |\n"
        "| --- | --- |\n"
        "| Vượt đèn đỏ | 4-6 triệu |\n\n"
        "| Hành vi | Mức phạt |\n"
        "| --- | --- |\n"
        "| Quên bằng lái | 200-300 nghìn |\n\n"
        "Điều 8. Quy định khác"
    )
    merged_1 = _merge_multipage_markdown_tables(repeated_header_doc)
    assert merged_1.count("| Hành vi | Mức phạt |") == 1
    assert "| Vượt đèn đỏ | 4-6 triệu |\n| Quên bằng lái | 200-300 nghìn |" in merged_1
    assert "Điều 8. Quy định khác" in merged_1

    # Trường hợp 2: bảng trang sau chỉ gồm các dòng dữ liệu nối tiếp cùng số cột
    continuation_doc = (
        "| Hành vi | Mức phạt |\n"
        "| --- | --- |\n"
        "| Vượt đèn đỏ | 4-6 triệu |\n\n"
        "| Đi ngược chiều | 4-6 triệu |"
    )
    merged_2 = _merge_multipage_markdown_tables(continuation_doc)
    assert "| Vượt đèn đỏ | 4-6 triệu |\n| Đi ngược chiều | 4-6 triệu |" in merged_2


def test_parent_child_context_expansion_enriches_child_khoan_with_sibling_context(
    tmp_path: Path,
):
    pipeline = _make_pipeline(tmp_path)
    long_filler = "Áp dụng đối với người điều khiển phương tiện thực hiện đúng quy trình xử lý vi phạm theo biên bản. " * 9
    doc_text = (
        "Chương II\nXỬ PHẠT VI PHẠM HÀNH CHÍNH\n\n"
        "Điều 99. Quy định thử nghiệm Parent-Child\n"
        f"1. Hành vi vi phạm tốc độ trên đường nội thị: phạt tiền từ 800.000 đồng đến 1.000.000 đồng. {long_filler}\n"
        f"2. Hành vi không nhường đường cho xe ưu tiên: phạt tiền từ 4.000.000 đồng đến 6.000.000 đồng. {long_filler}\n"
        "3. Ngoài việc bị áp dụng hình thức xử phạt chính, người vi phạm thực hiện hành vi quy định tại khoản 1 Điều này còn bị trừ điểm giấy phép lái xe là 02 điểm.\n"
    )
    meta = DocumentCreateMeta(
        so_hieu="999/2026/NĐ-CP",
        ten_van_ban="Nghị định kiểm thử Parent-Child",
        linh_vuc="giao_thong",
        trang_thai="con_hieu_luc",
        source_url="https://congbao.chinhphu.vn",
    )
    pipeline.ingest_text("pc_test.txt", doc_text, meta)

    struct_chunks = [
        c for c in pipeline.retriever._chunks["structure"].values() if c.dieu == "Điều 99"
    ]
    assert len(struct_chunks) >= 3
    child_k1 = next(c for c in struct_chunks if c.khoan == "Khoản 1")
    orig_content = child_k1.content

    from app.schemas import RetrievedChunkScore

    candidate = RetrievedChunkScore(
        chunk_id=child_k1.chunk_id,
        doc_id=child_k1.doc_id,
        so_hieu=child_k1.so_hieu,
        ten_van_ban=child_k1.ten_van_ban,
        linh_vuc=child_k1.linh_vuc,
        dieu=child_k1.dieu,
        khoan=child_k1.khoan,
        trang_thai=child_k1.trang_thai,
        source_url=child_k1.source_url,
        content=child_k1.content,
        rerank_score=0.9,
    )
    cites_expanded = pipeline._to_citations([candidate], expand_parent=True)
    cites_raw = pipeline._to_citations([candidate], expand_parent=False)
    assert "trừ điểm giấy phép lái xe là 02 điểm" in cites_expanded[0].excerpt
    assert cites_raw[0].excerpt == orig_content
    # Không làm thay đổi chunk.content gốc trong retriever
    assert pipeline.retriever._chunks["structure"][child_k1.chunk_id].content == orig_content


def test_reranker_supports_cohere_api_and_local_onnx_cross_encoder(monkeypatch):
    import app.rag.reranker as reranker_mod
    from app.rag.reranker import RerankerService
    from app.schemas import RetrievedChunkScore

    candidates = [
        RetrievedChunkScore(
            chunk_id="c1",
            doc_id="d1",
            so_hieu="168/2024/NĐ-CP",
            ten_van_ban="NĐ 168",
            dieu="Điều 1",
            khoan="Khoản 1",
            trang_thai="con_hieu_luc",
            source_url="https://vbpl.vn",
            content="Phạm vi điều chỉnh chung về giao thông đường bộ.",
            rrf_score=0.03,
        ),
        RetrievedChunkScore(
            chunk_id="c2",
            doc_id="d1",
            so_hieu="168/2024/NĐ-CP",
            ten_van_ban="NĐ 168",
            dieu="Điều 7",
            khoan="Khoản 1",
            trang_thai="con_hieu_luc",
            source_url="https://vbpl.vn",
            content="Vượt đèn đỏ bị phạt tiền từ 4 đến 6 triệu đồng.",
            rrf_score=0.02,
        ),
    ]

    # 1. Cohere v2/rerank API
    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {"index": 1, "relevance_score": 0.94},
                    {"index": 0, "relevance_score": 0.11},
                ]
            }

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            assert "cohere.com/v2/rerank" in url
            assert headers["Authorization"] == "Bearer test-cohere-key"
            return FakeResp()

    monkeypatch.setattr(reranker_mod.httpx, "AsyncClient", FakeAsyncClient)
    cohere_svc = RerankerService(
        Settings(reranker_provider="cohere", cohere_api_key="test-cohere-key")
    )
    res_cohere = asyncio.run(cohere_svc.rerank("vượt đèn đỏ", candidates, top_k=2))
    assert res_cohere[0].chunk_id == "c2"
    assert res_cohere[0].rerank_score == 0.94

    # 2. Local ONNX Cross-Encoder (logit âm/dương được chuẩn hóa sigmoid về [0, 1])
    class FakeOnnxCrossEncoder:
        def rerank(self, query, docs):
            return [-3.0, 2.5]

    onnx_svc = RerankerService(Settings(reranker_provider="local_onnx"))
    monkeypatch.setattr(onnx_svc, "_load_onnx_reranker", lambda: FakeOnnxCrossEncoder())
    res_onnx = asyncio.run(onnx_svc.rerank("vượt đèn đỏ", candidates, top_k=2))
    assert res_onnx[0].chunk_id == "c2"
    assert 0.9 < res_onnx[0].rerank_score <= 1.0
    assert 0.0 <= res_onnx[1].rerank_score < 0.1


def test_qdrant_retriever_recreates_collection_on_dim_mismatch_and_syncs(
    tmp_path: Path, monkeypatch
):
    import sys
    import types
    from app.rag.embeddings import EmbeddingService
    from app.rag.retriever import HybridRetriever
    from app.schemas import ChunkItem

    events: list[tuple] = []

    class FakeVectorsCfg:
        def __init__(self, size: int):
            self.size = size

    class FakeInfo:
        def __init__(self, size: int, points_count: int = 0):
            self.config = types.SimpleNamespace(
                params=types.SimpleNamespace(vectors=FakeVectorsCfg(size))
            )
            self.points_count = points_count

    class FakeQdrantClient:
        def __init__(self, url=None, api_key=None, timeout=None):
            self.exists = True
            self.size = 384  # mô phỏng khác dim với local_hash (256)

        def collection_exists(self, name):
            return self.exists

        def get_collection(self, name):
            return FakeInfo(self.size, points_count=0)

        def delete_collection(self, name):
            events.append(("delete", name))
            self.exists = False

        def create_collection(self, collection_name, vectors_config):
            events.append(("create", collection_name, vectors_config.size))
            self.exists = True
            self.size = vectors_config.size

        def create_payload_index(self, collection_name, field_name, field_schema):
            events.append(("index", field_name))

        def upsert(self, collection_name, points):
            events.append(("upsert", len(points)))

    import qdrant_client

    monkeypatch.setattr(qdrant_client, "QdrantClient", FakeQdrantClient)

    settings = Settings(
        sqlite_path=str(tmp_path / "qdrant_test.db"),
        vector_backend="qdrant",
        embedding_provider="local_hash",
        embedding_dim=256,
        qdrant_collection="test_legal",
    )
    embedder = EmbeddingService(settings)
    retriever = HybridRetriever(settings=settings, embedding_service=embedder)

    assert retriever.backend == "qdrant"
    assert ("delete", "test_legal") in events
    assert ("create", "test_legal", embedder.dim) in events
    indexed_fields = {e[1] for e in events if e[0] == "index"}
    assert {"strategy", "trang_thai", "linh_vuc", "doc_id"} <= indexed_fields

    chunk = ChunkItem(
        chunk_id="c_q1",
        doc_id="d_q1",
        strategy="structure",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="NĐ 168",
        linh_vuc="giao_thong",
        dieu="Điều 7",
        trang_thai="con_hieu_luc",
        source_url="https://vbpl.vn",
        content="Vượt đèn đỏ bị phạt tiền.",
    )
    retriever.add_chunks([chunk])
    assert ("upsert", 1) in events


def test_expanded_legal_dictionary_and_colloquial_mapping_covers_six_domains():
    from app.rag.query_analyzer import expand_legal_terms
    from app.rag.tokenizer import extract_legal_compounds

    # Phủ đủ 6 nhóm pháp luật Demo
    assert "lạng_lách_đánh_võng" in extract_legal_compounds("Hành vi lạng lách đánh võng trên đường bộ.")
    assert "hợp_đồng_vay_tài_sản" in extract_legal_compounds("Tranh chấp hợp đồng vay tài sản và đặt cọc.")
    assert "tội_lừa_đảo_chiếm_đoạt_tài_sản" in extract_legal_compounds("Xử lý tội lừa đảo chiếm đoạt tài sản.")
    assert "khiếu_nại_quyết_định_hành_chính" in extract_legal_compounds("Thủ tục khiếu nại quyết định hành chính.")
    assert "giao_dịch_thương_mại_điện_tử" in extract_legal_compounds("Thuế giao dịch thương mại điện tử.")
    assert "trục_xuất_người_nước_ngoài" in extract_legal_compounds("Biện pháp trục xuất người nước ngoài.")

    assert "chở quá số người quy định" in expand_legal_terms("Chạy xe máy kẹp 3 bị phạt bao nhiêu?")
    assert "đặt cọc" in expand_legal_terms("Bên bán hủy hợp đồng thì có bị mất cọc không?")
    assert "tội cố ý gây thương tích" in expand_legal_terms("Đánh người gây thương tích thì bị xử lý sao?")
    assert "thời hiệu xử phạt vi phạm hành chính" in expand_legal_terms("Đã hết hạn xử phạt rồi thì sao?")
    assert "thương mại điện tử" in expand_legal_terms("Bán hàng online có phải nộp thuế không?")
    assert "thị thực" in expand_legal_terms("Người nước ngoài quá hạn visa xử lý thế nào?")


def test_query_decomposition_handles_five_violation_scenario(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    query = (
        "Tôi đi xe máy không đội mũ bảo hiểm, vượt đèn đỏ, đi ngược chiều, "
        "quên mang bằng lái và uống rượu lái xe nồng độ cồn 0,3 mg/lít khí thở, "
        "sau đó có bị giữ xe không?"
    )
    resp = asyncio.run(
        pipeline.answer(ChatRequest(query=query, mode="hybrid", only_effective=True, top_k=6), log=False)
    )
    assert resp.is_scenario is True
    assert len(resp.sub_queries) >= 4
    assert resp.refused is False
    articles = {c.dieu for c in resp.citations}
    assert {"Điều 7", "Điều 18", "Điều 48"} <= articles


def test_threshold_refusal_accuracy_exceeds_90_percent_on_diverse_out_of_scope(tmp_path: Path):
    pipeline = _make_pipeline(tmp_path)
    out_of_scope_queries = [
        "Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng quy định thế nào?",
        "Cách tính thuế thu nhập cá nhân khi chuyển nhượng cổ phiếu là bao nhiêu?",
        "Người sử dụng lao động đơn phương chấm dứt hợp đồng lao động cần báo trước bao nhiêu ngày?",
        "Tội lừa đảo chiếm đoạt tài sản bị phạt tù tối đa bao nhiêu năm?",
        "Thủ tục tách thửa sang tên sổ đỏ đất thổ cư mất bao lâu?",
        "Người nước ngoài bị quá hạn visa tại Việt Nam có bị trục xuất không?",
        "Hợp đồng thuê nhà không công chứng có hiệu lực pháp lý không?",
        "Bán hàng online trên sàn thương mại điện tử có phải kê khai thuế giá trị gia tăng không?",
        "Thời hiệu khởi kiện vụ án dân sự về thừa kế di chúc là bao nhiêu năm?",
        "Hôm nay thời tiết Hà Nội bao nhiêu độ và ngày mai có mưa không?",
    ]
    refused_count = 0
    false_positives: list[tuple[str, list[tuple[str, float]]]] = []
    for q in out_of_scope_queries:
        resp = asyncio.run(
            pipeline.answer(ChatRequest(query=q, mode="hybrid", only_effective=True, top_k=5), log=False)
        )
        if resp.refused:
            refused_count += 1
        else:
            false_positives.append((q, [(c.dieu, c.score) for c in resp.citations]))

    refusal_accuracy = refused_count / len(out_of_scope_queries)
    assert refusal_accuracy >= 0.90, (
        f"Refusal accuracy={refusal_accuracy:.2%}, false_positives={false_positives}"
    )

    in_scope_queries = [
        "Theo Điều 7, hành vi vượt đèn đỏ xe máy bị phạt bao nhiêu tiền?",
        "Đi xe máy quên mang bằng lái thì phạt thế nào?",
        "Giấy phép lái xe có bao nhiêu điểm trong một năm?",
        "Nồng độ cồn 0,3 mg/l khí thở có bị tạm giữ xe không?",
    ]
    for q in in_scope_queries:
        resp = asyncio.run(
            pipeline.answer(ChatRequest(query=q, mode="hybrid", only_effective=True, top_k=5), log=False)
        )
        assert resp.refused is False, f"Câu trong phạm vi bị từ chối nhầm: {q}"


def test_crag_grounding_extracts_official_urls_and_handles_timeout_safely():
    import types
    from app.rag.llm import LLMService, REFUSAL_MESSAGE

    svc = LLMService(
        Settings(
            llm_provider="mock",
            tavily_api_key="",
            serper_api_key="",
            brave_search_api_key="",
        )
    )

    class FakeModelsOK:
        def generate_content(self, model, contents, config):
            return types.SimpleNamespace(
                text="Tóm tắt căn cứ từ Công báo Chính phủ.",
                candidates=[
                    types.SimpleNamespace(
                        grounding_metadata=types.SimpleNamespace(
                            grounding_chunks=[
                                types.SimpleNamespace(
                                    web=types.SimpleNamespace(
                                        title="Trang thương mại",
                                        uri="https://example.com/bai-viet",
                                    )
                                ),
                                types.SimpleNamespace(
                                    web=types.SimpleNamespace(
                                        title="CSDL Quốc gia VBPL",
                                        uri="https://vbpl.vn/bo-luat-lao-dong",
                                    )
                                ),
                                types.SimpleNamespace(
                                    web=types.SimpleNamespace(
                                        title="Công báo Chính phủ",
                                        uri="https://congbao.chinhphu.vn/van-ban/18-vbhn.htm",
                                    )
                                ),
                            ]
                        )
                    )
                ],
            )

    svc._gemini_clients = [types.SimpleNamespace(models=FakeModelsOK())]
    ok, text = svc.generate_crag_answer("Quy định báo trước khi chấm dứt hợp đồng lao động?")
    assert ok is True
    assert "[Nguồn tra cứu trực tuyến - Corrective RAG]" in text
    assert "**Nguồn tham chiếu trực tuyến:**" in text
    assert text.index("https://vbpl.vn/bo-luat-lao-dong") < text.index("https://example.com/bai-viet")
    assert text.index("https://congbao.chinhphu.vn/van-ban/18-vbhn.htm") < text.index("https://example.com/bai-viet")

    class FakeModelsTimeout:
        def generate_content(self, model, contents, config):
            raise TimeoutError("Hết thời gian chờ Google Search Grounding")

    svc._gemini_clients = [types.SimpleNamespace(models=FakeModelsTimeout())]
    svc.settings.api_max_retries = 0
    ok_err, msg_err = svc.generate_crag_answer("Câu hỏi gây timeout?")
    assert ok_err is False
    assert msg_err == REFUSAL_MESSAGE


def test_seed_sample_documents_skips_existing_so_hieu_without_integrity_error(tmp_path: Path):
    settings = Settings(
        sqlite_path=str(tmp_path / "seed_dup.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)

    # Giả lập đã nạp sẵn bản toàn văn 168/2024/NĐ-CP và 100/2019/NĐ-CP với tên file khác bản mẫu
    pipeline.ingest_text(
        "full_nd_168_2024.txt",
        "Điều 1. Toàn văn Nghị định 168/2024/NĐ-CP bản chính thức có độ dài đủ lớn để lưu trữ.",
        DocumentCreateMeta(
            so_hieu="168/2024/NĐ-CP",
            ten_van_ban="Toàn văn Nghị định 168/2024/NĐ-CP",
            trang_thai="con_hieu_luc",
            source_url="https://congbao.chinhphu.vn",
        ),
    )
    seeded = pipeline.seed_sample_documents()
    assert len(seeded) == 2
    by_so_hieu = {d.so_hieu: d for d in seeded}
    # Giữ nguyên bản toàn văn đã tồn tại, không ghi đè thành file mẫu
    assert by_so_hieu["168/2024/NĐ-CP"].filename == "full_nd_168_2024.txt"
    assert by_so_hieu["100/2019/NĐ-CP"].filename == "mau_nd_100_2019_gtdb.txt"


def test_vectorized_memory_search_and_o1_article_siblings(tmp_path: Path):
    import numpy as np

    pipeline = _make_pipeline(tmp_path)
    retriever = pipeline.retriever
    assert retriever._vec_matrix["structure"] is not None
    assert retriever._vec_matrix["structure"].shape[0] == len(retriever._chunks["structure"])

    # Sibling lookup O(1) trả đúng các khoản của cùng Điều
    siblings = retriever.get_article_siblings(
        next(iter(retriever._chunks["structure"].values())).doc_id,
        "Điều 7",
    )
    assert siblings and all(c.dieu == "Điều 7" for c in siblings)

    # Tìm kiếm vectorized khớp mask only_effective và linh_vuc
    q_vec = np.asarray(pipeline.embedder.embed_query("vượt đèn đỏ xe máy"), dtype=np.float32)
    hits_eff = retriever._vector_search_with_vec(q_vec, "structure", True, 5, "giao_thong")
    assert hits_eff
    assert all(
        retriever._chunks["structure"][cid].trang_thai == "con_hieu_luc"
        and retriever._chunks["structure"][cid].linh_vuc == "giao_thong"
        for cid, _ in hits_eff
    )

    # Sau khi đổi trạng thái 168/2024 sang hết hiệu lực, mask vectorized cập nhật ngay
    doc_168 = pipeline.store.find_document_by_so_hieu("168/2024/NĐ-CP")
    assert doc_168 is not None
    pipeline.update_status(doc_168.doc_id, "het_hieu_luc")
    hits_after = retriever._vector_search_with_vec(q_vec, "structure", True, 5, "giao_thong")
    assert hits_after == []


def test_pipeline_honors_settings_defaults_for_top_k_and_crag(tmp_path: Path, monkeypatch):
    settings = Settings(
        sqlite_path=str(tmp_path / "defaults_test.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
        top_k_final=2,
        enable_crag_default=True,
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)
    pipeline.seed_sample_documents()

    crag_calls = {"count": 0}

    def fake_crag(query: str) -> tuple[bool, str]:
        crag_calls["count"] += 1
        return True, "**[Nguồn tra cứu trực tuyến - Corrective RAG]** Kết quả giả lập."

    monkeypatch.setattr(pipeline.llm, "generate_crag_answer", fake_crag)

    # Khi không truyền enable_crag / top_k, pipeline dùng giá trị mặc định trong Settings
    resp_oos = asyncio.run(
        pipeline.answer(
            ChatRequest(query="Thuế du hành vũ trụ ở sao Hỏa là bao nhiêu?", mode="hybrid"),
            log=False,
        )
    )
    assert crag_calls["count"] == 1
    assert resp_oos.used_crag is True
    assert resp_oos.refused is False

    resp_naive = asyncio.run(
        pipeline.answer(
            ChatRequest(query="vượt đèn đỏ xe máy", mode="naive"),
            log=False,
        )
    )
    assert len(resp_naive.retrieved_chunks) <= 2


def test_store_migrates_legacy_domain_ids_and_splits_catalog_laws(tmp_path: Path):
    import sqlite3

    db_path = tmp_path / "legacy_domains.db"
    store = MetadataStore(db_path)
    # Giả lập dữ liệu cũ dùng 3 mã lĩnh vực trước đây
    conn = sqlite3.connect(str(db_path))
    try:
        conn.executemany(
            """
            INSERT INTO documents (doc_id, so_hieu, ten_van_ban, loai_van_ban, linh_vuc, created_at)
            VALUES (?, ?, ?, ?, ?, '2026-01-01T00:00:00+00:00')
            """,
            [
                ("d_gt", "168/2024/NĐ-CP", "NĐ 168", "Nghị định", "tai_nguyen_giao_thong"),
                ("d_ldd", "44/VBHN-VPQH", "Luật Đất đai", "Văn bản hợp nhất", "tai_nguyen_giao_thong"),
                ("d_blld", "18/VBHN-VPQH", "Bộ luật Lao động", "Văn bản hợp nhất", "thuong_mai_kinh_te"),
                ("d_xnc", "62/VBHN-VPQH", "Luật Xuất nhập cảnh", "Văn bản hợp nhất", "quoc_te"),
                ("d_custom", "99/2025/TT-BTC", "Thông tư mẫu", "Thông tư", "thuong_mai_kinh_te"),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    # Khởi tạo lại store -> tự động migrate theo catalog trước rồi mới chạy legacy aliases
    migrated = MetadataStore(db_path)
    docs = {d.so_hieu: d.linh_vuc for d in migrated.list_documents()}
    assert docs["168/2024/NĐ-CP"] == "giao_thong"
    assert docs["44/VBHN-VPQH"] == "dat_dai_moi_truong"
    assert docs["18/VBHN-VPQH"] == "kinh_te_lao_dong"
    assert docs["62/VBHN-VPQH"] == "hanh_chinh"
    assert docs["99/2025/TT-BTC"] == "kinh_te_lao_dong"


def test_reranker_batch_bm25_and_soft_criminal_noise_penalty():
    from app.rag.reranker import RerankerService, _should_penalize_criminal_noise
    from app.schemas import RetrievedChunkScore

    admin_q = "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và có nồng độ cồn thì bị phạt sao?"
    assert _should_penalize_criminal_noise(admin_q, linh_vuc="") is True
    assert _should_penalize_criminal_noise(admin_q, linh_vuc="hinh_su") is False
    assert (
        _should_penalize_criminal_noise(
            "Uống rượu lái xe gây tai nạn làm chết người có đi tù không?", linh_vuc=""
        )
        is False
    )
    assert (
        _should_penalize_criminal_noise(
            "Một người dùng thủ đoạn gian dối chiếm đoạt 15 triệu đồng thì phạm tội gì?",
            linh_vuc="",
        )
        is False
    )

    svc = RerankerService(Settings(reranker_provider="lexical"))
    base_kwargs = dict(
        dieu="Điều 7",
        khoan="",
        trang_thai="con_hieu_luc",
        source_url="https://vbpl.vn",
        rrf_score=0.03,
        vector_score=0.75,
        content=(
            "[Văn bản | Điều 7] Phạt tiền đối với người điều khiển xe mô tô, xe gắn máy "
            "trong máu hoặc hơi thở có nồng độ cồn, không mang theo giấy phép lái xe."
        ),
    )
    crim = RetrievedChunkScore(
        chunk_id="c_crim",
        doc_id="d_crim",
        so_hieu="135/VBHN-VPQH",
        ten_van_ban="Bộ luật Hình sự",
        linh_vuc="hinh_su",
        bm25_score=60.0,
        **base_kwargs,
    )
    traf = RetrievedChunkScore(
        chunk_id="c_traf",
        doc_id="d_traf",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định 168",
        linh_vuc="giao_thong",
        bm25_score=18.0,
        **base_kwargs,
    )

    # BM25 không bị bão hòa ở ngưỡng 8.0 khi batch có max_bm25 = 60.0
    s_low = svc._lexical_score(admin_q, traf, bm25_denom=60.0)
    s_high = svc._lexical_score(admin_q, crim, bm25_denom=60.0)
    assert s_high > s_low

    # Với câu hỏi phạt hành chính thuần túy, chunk hinh_su bị giảm trọng số mềm xuống sau giao_thong
    ranked_admin = asyncio.run(svc.rerank(admin_q, [crim, traf], top_k=2, linh_vuc=""))
    assert ranked_admin[0].chunk_id == "c_traf"
    assert ranked_admin[1].chunk_id == "c_crim"
    assert ranked_admin[1].rerank_score < s_high

    # Khi lọc rõ lĩnh vực hình sự hoặc có dấu hiệu tai nạn/chết người, không giảm điểm hình sự
    ranked_crim = asyncio.run(
        svc.rerank(
            "Uống rượu lái xe gây tai nạn chết người có đi tù không?",
            [crim, traf],
            top_k=2,
            linh_vuc="",
        )
    )
    assert ranked_crim[0].chunk_id == "c_crim"


def test_query_analyzer_inherits_vehicle_context_for_traffic_subqueries():
    from app.rag.query_analyzer import QueryAnalyzer

    analyzer = QueryAnalyzer(Settings(query_decompose_use_llm=False))
    query = (
        "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và có nồng độ cồn "
        "thì bị phạt sao, có bị giữ xe không?"
    )
    is_scenario, sub_queries = analyzer.analyze(query)
    assert is_scenario is True

    red_light_sqs = [sq for sq in sub_queries if "vượt đèn đỏ" in sq.lower()]
    assert red_light_sqs
    assert all("phạt" in sq.lower() for sq in red_light_sqs)

    alcohol_sqs = [sq for sq in sub_queries if "nồng độ cồn" in sq.lower()]
    assert alcohol_sqs
    assert all("xe mô tô" in sq.lower() for sq in alcohol_sqs)

    impound_sqs = [sq for sq in sub_queries if "giữ xe" in sq.lower() and "nồng độ cồn" not in sq.lower()]
    assert impound_sqs
    assert all("xe mô tô" not in sq.lower() for sq in impound_sqs)


def test_pipeline_preserves_subquery_top1_and_bounds_crag_timeout(tmp_path: Path, monkeypatch):
    import threading
    import time as time_mod

    settings = Settings(
        sqlite_path=str(tmp_path / "crag_timeout.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
        crag_timeout_seconds=5.0,
        enable_crag_default=True,
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)
    pipeline.seed_sample_documents()

    # 1. Xác nhận top-1 của mỗi sub-query độc lập (Điều 7, Điều 18, Điều 48) không bị cắt mất
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query=(
                    "Tôi đi xe máy vượt đèn đỏ, quên mang bằng lái và đo nồng độ cồn ra "
                    "0,3 mg/lít khí thở thì bị phạt sao, có bị giữ xe không?"
                ),
                mode="hybrid",
                top_k=5,
                enable_crag=False,
            ),
            log=False,
        )
    )
    assert resp.refused is False
    articles = {c.dieu for c in resp.citations}
    assert {"Điều 7", "Điều 18", "Điều 48"}.issubset(articles)

    # 2. Xác nhận _run_crag_with_timeout bắt TimeoutError và trả về thông báo từ chối an toàn
    release = threading.Event()

    def slow_crag(query: str) -> tuple[bool, str]:
        release.wait(timeout=12.0)
        return True, "late"

    monkeypatch.setattr(pipeline.llm, "generate_crag_answer", slow_crag)

    async def _run_and_release():
        t0 = time_mod.perf_counter()
        ok_res, msg_res = await pipeline._run_crag_with_timeout("Câu hỏi ngoài phạm vi")
        elapsed_res = time_mod.perf_counter() - t0
        release.set()
        return ok_res, msg_res, elapsed_res

    ok_real, msg_real, elapsed = asyncio.run(_run_and_release())
    assert ok_real is False
    assert 6.5 <= elapsed < 9.0
    assert "chưa có điều khoản đủ độ tin cậy" in msg_real


def test_reranker_penalizes_conflicting_vehicle_type_in_traffic_queries():
    from app.rag.reranker import RerankerService, _detect_exclusive_vehicle
    from app.schemas import RetrievedChunkScore

    moto_q = "Tôi đi xe máy vượt đèn đỏ và có nồng độ cồn thì bị phạt sao?"
    mixed_q = "Tôi đi xe máy và xe ô tô có nồng độ cồn thì bị phạt sao?"
    assert _detect_exclusive_vehicle(moto_q) == "moto"
    assert _detect_exclusive_vehicle(mixed_q) == ""

    svc = RerankerService(Settings(reranker_provider="lexical"))
    common = dict(
        doc_id="d_168",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định 168",
        linh_vuc="giao_thong",
        khoan="",
        trang_thai="con_hieu_luc",
        source_url="https://vbpl.vn",
        rrf_score=0.03,
        vector_score=0.72,
    )
    bike = RetrievedChunkScore(
        chunk_id="c_bike",
        dieu="Điều 9",
        bm25_score=22.0,
        content="[168/2024/NĐ-CP | Điều 9] Phạt tiền người điều khiển xe đạp, xe thô sơ trong máu hoặc hơi thở có nồng độ cồn.",
        **common,
    )
    moto = RetrievedChunkScore(
        chunk_id="c_moto",
        dieu="Điều 7",
        bm25_score=20.0,
        content="[168/2024/NĐ-CP | Điều 7] Phạt tiền người điều khiển xe mô tô, xe gắn máy trong máu hoặc hơi thở có nồng độ cồn.",
        **common,
    )

    ranked_moto = asyncio.run(svc.rerank(moto_q, [bike, moto], top_k=2))
    assert ranked_moto[0].chunk_id == "c_moto"
    assert ranked_moto[1].chunk_id == "c_bike"

    # Khi hỏi cả xe máy và ô tô (đa phương tiện), không áp dụng hệ số phạt lệch xe
    ranked_mixed = asyncio.run(svc.rerank(mixed_q, [bike, moto], top_k=2))
    assert {x.chunk_id for x in ranked_mixed} == {"c_bike", "c_moto"}
    bike_mixed_score = next(x.rerank_score for x in ranked_mixed if x.chunk_id == "c_bike")
    bike_moto_score = next(x.rerank_score for x in ranked_moto if x.chunk_id == "c_bike")
    assert bike_moto_score < bike_mixed_score


def test_partial_grounded_answer_with_stray_ungrounded_marker_stays_grounded(
    tmp_path: Path, monkeypatch
):
    from app.rag.llm import is_ungrounded_llm_answer

    partial_text = (
        "[KHÔNG_ĐỦ_CĂN_CỨ] Các đoạn căn cứ không nêu đầy đủ mức phạt cho lỗi quên mang bằng lái "
        "xe máy không kinh doanh vận tải [Nguồn 4]. Tuy nhiên, đối với nồng độ cồn vượt 0,4 mg/1 lít khí thở, "
        "mức phạt tiền từ 6.000.000 đồng đến 8.000.000 đồng và trừ 12 điểm giấy phép lái xe [Nguồn 1]."
    )
    ungrounded, cleaned = is_ungrounded_llm_answer(partial_text)
    assert ungrounded is False
    assert "[KHÔNG_ĐỦ_CĂN_CỨ]" not in cleaned
    assert "6.000.000 đồng" in cleaned

    pipeline = _make_pipeline(tmp_path)
    monkeypatch.setattr(
        pipeline.llm,
        "generate_answer_with_meta",
        lambda q, c, sq: (partial_text, "gemini"),
    )
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Mức phạt vượt đèn đỏ xe máy hiện hành là bao nhiêu?",
                mode="hybrid",
                only_effective=True,
                top_k=5,
            ),
            log=False,
        )
    )
    assert resp.refused is False
    assert len(resp.citations) > 0
    assert "[KHÔNG_ĐỦ_CĂN_CỨ]" not in resp.answer


def test_crag_quota_429_reports_clear_quota_message(tmp_path: Path):
    import types

    pipeline = _make_pipeline(tmp_path)

    class FakeQuotaModels:
        def generate_content(self, model, contents, config):
            raise RuntimeError("429 RESOURCE_EXHAUSTED: You exceeded your current quota")

    pipeline.llm._gemini_clients = [types.SimpleNamespace(models=FakeQuotaModels())]
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(
                query="Thuế du hành vũ trụ ở sao Hỏa là bao nhiêu?",
                mode="hybrid",
                only_effective=True,
                enable_crag=True,
                top_k=5,
            ),
            log=False,
        )
    )
    assert resp.refused is True
    assert resp.used_crag is False
    assert "429" in resp.answer
    assert "bật chế độ tra cứu bổ sung" not in resp.answer


def test_crag_tavily_web_search_synthesizes_and_prioritizes_official_links(monkeypatch):
    import httpx
    from app.rag.llm import LLMService

    settings = Settings(
        llm_provider="mock",
        tavily_api_key="tvly-test-key",
    )
    svc = LLMService(settings)
    assert svc.crag_search_provider == "tavily"

    class FakeResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "title": "Bài viết tổng hợp bên thứ ba",
                        "url": "https://example.com/luat-nha-o",
                        "content": "Tóm tắt về Luật Nhà ở 2023.",
                    },
                    {
                        "title": "Luật Nhà ở 2023 - VBPL",
                        "url": "https://vbpl.vn/bo-xay-dung/luat-nha-o-2023",
                        "content": "Luật Nhà ở số 27/2023/QH15 quy định về thời hạn sử dụng nhà chung cư.",
                    },
                    {
                        "title": "Công báo Chính phủ - Luật Nhà ở",
                        "url": "https://congbao.chinhphu.vn/van-ban/27-2023-qh15.htm",
                        "content": "Hiệu lực thi hành từ ngày 01/8/2024.",
                    },
                ]
            }

    monkeypatch.setattr(httpx.Client, "post", lambda self, *args, **kwargs: FakeResp())

    ok, text = svc.generate_crag_answer("Luật Nhà ở 2023 quy định thời hạn sử dụng nhà chung cư?")
    assert ok is True
    assert "[Nguồn tra cứu trực tuyến - Corrective RAG (Tavily)]" in text
    assert "**Nguồn tham chiếu trực tuyến:**" in text
    assert text.index("https://vbpl.vn/bo-xay-dung/luat-nha-o-2023") < text.index(
        "https://example.com/luat-nha-o"
    )
    assert text.index("https://congbao.chinhphu.vn/van-ban/27-2023-qh15.htm") < text.index(
        "https://example.com/luat-nha-o"
    )


def test_crag_serper_fallback_and_health_provider_field(tmp_path: Path, monkeypatch):
    import httpx
    import app.main as main_mod
    from app.rag.web_search import WebSearchService

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "serper_health.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
        tavily_api_key="",
        serper_api_key="serper-test-key",
        brave_search_api_key="",
    )

    class FakeSerperResp:
        def raise_for_status(self):
            return None

        def json(self):
            return {
                "organic": [
                    {
                        "title": "Luật Việc làm - Bảo hiểm thất nghiệp",
                        "link": "https://vbpl.vn/luat-viec-lam",
                        "snippet": "Điều 49 quy định điều kiện hưởng trợ cấp thất nghiệp.",
                    }
                ]
            }

    monkeypatch.setattr(httpx.Client, "post", lambda self, *args, **kwargs: FakeSerperResp())
    ws = WebSearchService(isolated_settings)
    provider, results = ws.search("điều kiện hưởng bảo hiểm thất nghiệp")
    assert provider == "serper"
    assert len(results) == 1
    assert results[0].url == "https://vbpl.vn/luat-viec-lam"

    monkeypatch.setattr(main_mod, "settings", isolated_settings)
    app = create_app()
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["crag_search_provider"] == "serper"


def test_crag_web_search_still_refuses_fictional_query_when_llm_marks_ungrounded(monkeypatch):
    from app.rag.llm import LLMService, REFUSAL_MESSAGE
    from app.rag.web_search import WebSearchResult

    svc = LLMService(Settings(llm_provider="mock", tavily_api_key="tvly-test-key"))
    monkeypatch.setattr(
        svc.web_search,
        "search",
        lambda q, max_results=5, timeout=10.0: (
            "tavily",
            [
                WebSearchResult(
                    title="Sao Hỏa - Wikipedia",
                    url="https://vi.wikipedia.org/wiki/Sao_H%E1%BB%8Fa",
                    snippet="Sao Hỏa là hành tinh thứ tư tính từ Mặt Trời.",
                )
            ],
        ),
    )
    monkeypatch.setattr(
        svc,
        "_generate_raw_with_chain",
        lambda sys_p, usr_p: ("[KHÔNG_ĐỦ_CĂN_CỨ] Kết quả không chứa quy định thuế sao Hỏa.", "gemini"),
    )

    ok, msg = svc.generate_crag_answer("Thuế du hành vũ trụ ở sao Hỏa là bao nhiêu?")
    assert ok is False
    assert msg == REFUSAL_MESSAGE


def test_seed_official_corpus_skips_existing_so_hieu_by_default(tmp_path: Path, monkeypatch):
    import json
    import app.rag.pipeline as pipeline_mod

    fake_root = tmp_path / "fake_proj"
    corpus_dir = fake_root / "data" / "raw" / "corpus"
    corpus_dir.mkdir(parents=True)
    (corpus_dir / "doc_a.txt").write_text(
        "Điều 1. Nội dung mới từ file corpus A dài đủ để nạp thử nghiệm.", encoding="utf-8"
    )
    (corpus_dir / "doc_b.txt").write_text(
        "Điều 1. Nội dung văn bản B mới nạp lần đầu dài đủ để nạp thử nghiệm.", encoding="utf-8"
    )
    (corpus_dir / "manifest.json").write_text(
        json.dumps(
            [
                {
                    "filename": "doc_a.txt",
                    "so_hieu": "168/2024/NĐ-CP",
                    "ten_van_ban": "NĐ 168 mới",
                    "linh_vuc": "giao_thong",
                },
                {
                    "filename": "doc_b.txt",
                    "so_hieu": "99/2025/NĐ-CP",
                    "ten_van_ban": "NĐ 99 mới",
                    "linh_vuc": "hanh_chinh",
                },
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(pipeline_mod, "PROJECT_ROOT", fake_root)

    settings = Settings(
        sqlite_path=str(tmp_path / "seed_corpus.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)

    # Nạp sẵn 168/2024 với tên file khác -> seed_official_corpus() mặc định phải giữ nguyên
    pipeline.ingest_text(
        "existing_168.txt",
        "Điều 1. Bản 168/2024/NĐ-CP đã nạp sẵn từ trước có đủ nội dung.",
        DocumentCreateMeta(
            so_hieu="168/2024/NĐ-CP",
            ten_van_ban="NĐ 168 đã có",
            linh_vuc="giao_thong",
            trang_thai="con_hieu_luc",
        ),
    )

    result = pipeline.seed_official_corpus()
    by_so_hieu = {d.so_hieu: d for d in result}
    assert by_so_hieu["168/2024/NĐ-CP"].filename == "existing_168.txt"
    assert by_so_hieu["99/2025/NĐ-CP"].filename == "doc_b.txt"


def test_api_search_endpoint_retrieval_only_and_zero_llm_calls(tmp_path: Path, monkeypatch):
    import app.main as main_mod

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "search_api.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
        tavily_api_key="",
        serper_api_key="",
        brave_search_api_key="",
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)

    app = create_app()
    with TestClient(app) as client:
        seed_resp = client.post("/api/documents/seed-sample")
        assert seed_resp.status_code == 200

        def _forbid_llm(*args, **kwargs):
            raise AssertionError("LLM must not be called by /api/search")

        monkeypatch.setattr(app.state.pipeline.llm, "generate_answer_with_meta", _forbid_llm)
        monkeypatch.setattr(app.state.pipeline.llm, "generate_answer", _forbid_llm)

        r_ok = client.post(
            "/api/search",
            json={"query": "vượt đèn đỏ xe mô tô", "only_effective": True, "top_k": 5},
        )
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["total"] >= 1
        assert body["latency_ms"] >= 0
        assert all(c["so_hieu"] == "168/2024/NĐ-CP" for c in body["citations"])

        r_match_type = client.post(
            "/api/search",
            json={
                "query": "vượt đèn đỏ xe mô tô",
                "loai_van_ban": "Nghị định",
                "only_effective": True,
                "top_k": 5,
            },
        )
        assert r_match_type.status_code == 200
        assert r_match_type.json()["total"] >= 1

        r_miss_type = client.post(
            "/api/search",
            json={
                "query": "vượt đèn đỏ xe mô tô",
                "loai_van_ban": "Luật",
                "only_effective": True,
                "top_k": 5,
            },
        )
        assert r_miss_type.status_code == 200
        assert r_miss_type.json()["total"] == 0
        assert r_miss_type.json()["citations"] == []

        r_oos = client.post(
            "/api/search",
            json={"query": "thuế du hành vũ trụ ở sao Hỏa", "only_effective": True, "top_k": 5},
        )
        assert r_oos.status_code == 200
        assert r_oos.json()["total"] == 0
        assert r_oos.json()["citations"] == []


def test_api_eval_results_endpoint_statuses(tmp_path: Path, monkeypatch):
    import json
    import app.api.routes_eval as routes_eval_mod
    import app.main as main_mod

    isolated_settings = Settings(
        sqlite_path=str(tmp_path / "eval_api.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    monkeypatch.setattr(main_mod, "settings", isolated_settings)

    eval_file = tmp_path / "ablation_results.json"
    monkeypatch.setattr(routes_eval_mod, "EVAL_RESULTS_PATH", eval_file)

    app = create_app()
    with TestClient(app) as client:
        # 1. Thiếu file -> 404
        r_missing = client.get("/api/eval/results")
        assert r_missing.status_code == 404

        # 2. JSON lỗi cú pháp -> 500
        eval_file.write_text("{invalid", encoding="utf-8")
        r_bad_json = client.get("/api/eval/results")
        assert r_bad_json.status_code == 500

        # 3. Thiếu trường 'results' -> 422
        eval_file.write_text(
            json.dumps({"dataset": "x", "num_questions": 0}),
            encoding="utf-8",
        )
        r_invalid_schema = client.get("/api/eval/results")
        assert r_invalid_schema.status_code == 422

        # 4. File hợp lệ -> 200 kèm chỉ số tùy chọn
        eval_file.write_text(
            json.dumps(
                {
                    "dataset": "data/eval/golden_dataset.scenarios.json",
                    "num_questions": 60,
                    "results": {
                        "C1_Naive_Fixed_Vector": {
                            "recall_at_5": 0.72,
                            "mrr": 0.61,
                            "ndcg_at_5": 0.65,
                            "refusal_accuracy": 0.0,
                            "avg_latency_ms": 0.5,
                        },
                        "C4_Full_Hybrid_Rerank_Decomp": {
                            "recall_at_5": 0.94,
                            "mrr": 0.88,
                            "ndcg_at_5": 0.91,
                            "refusal_accuracy": 1.0,
                            "avg_latency_ms": 14.2,
                            "faithfulness": 0.92,
                        },
                    },
                }
            ),
            encoding="utf-8",
        )
        r_ok = client.get("/api/eval/results")
        assert r_ok.status_code == 200
        payload = r_ok.json()
        assert payload["dataset"] == "data/eval/golden_dataset.scenarios.json"
        assert payload["num_questions"] == 60
        assert payload["updated_at"]
        c4 = payload["results"]["C4_Full_Hybrid_Rerank_Decomp"]
        assert c4["refusal_accuracy"] == 1.0
        assert c4["faithfulness"] == 0.92


def test_ablation_doc_aware_hit_and_golden_dataset_valid():
    import importlib.util
    import json
    from app.config import PROJECT_ROOT
    from app.schemas import RetrievedChunkScore

    ablation_path = PROJECT_ROOT / "eval" / "run_ablation.py"
    spec = importlib.util.spec_from_file_location("run_ablation_mod", ablation_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    wrong_doc_chunk = RetrievedChunkScore(
        chunk_id="c1",
        doc_id="d1",
        so_hieu="91/2015/QH13",
        ten_van_ban="Bộ luật Dân sự 2015",
        dieu="Điều 7",
        content="[91/2015/QH13 | Điều 7] Nội dung khác.",
    )
    right_doc_chunk = RetrievedChunkScore(
        chunk_id="c2",
        doc_id="d2",
        so_hieu="168/2024/NĐ-CP",
        ten_van_ban="Nghị định 168/2024/NĐ-CP",
        dieu="Điều 7",
        content="[168/2024/NĐ-CP | Điều 7] Xử phạt vượt đèn đỏ xe mô tô.",
    )

    assert mod._extract_article_hit(wrong_doc_chunk, ["Điều 7"], expected_docs=["168/2024/NĐ-CP"]) is None
    assert mod._extract_article_hit(right_doc_chunk, ["Điều 7"], expected_docs=["168/2024/NĐ-CP"]) == "Điều 7"

    recall, mrr, ndcg = mod._compute_metrics_for_query(
        [wrong_doc_chunk, right_doc_chunk],
        ["Điều 7"],
        k=5,
        expected_docs=["168/2024/NĐ-CP"],
    )
    assert recall == 1.0
    assert mrr == 0.5
    assert 0.6 < ndcg < 0.7

    dataset_path = PROJECT_ROOT / "data" / "eval" / "golden_dataset.json"
    assert dataset_path.exists()
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert len(dataset) == 60
    ids = [item["id"] for item in dataset]
    assert len(set(ids)) == 60
    assert ids[0] == "S01" and ids[-1] == "S60"
    in_scope_count = sum(1 for item in dataset if not item.get("should_refuse", False))
    oos_count = sum(1 for item in dataset if item.get("should_refuse", False))
    assert in_scope_count >= 40
    assert oos_count >= 10


def test_out_of_vietnam_legal_scope_guard():
    from app.rag.query_analyzer import is_out_of_vietnam_legal_scope

    assert is_out_of_vietnam_legal_scope(
        "Quy định tốc độ tối đa trên đường cao tốc Autobahn tại Đức là bao nhiêu km/h?"
    )
    assert is_out_of_vietnam_legal_scope(
        "Thủ tục đăng ký bằng sáng chế tại Hoa Kỳ theo luật USPTO mất bao nhiêu phí?"
    )
    assert is_out_of_vietnam_legal_scope(
        "Cách xin giấy phép nhập cư vĩnh viễn tại Canada theo diện Express Entry?"
    )
    assert is_out_of_vietnam_legal_scope(
        "Tỷ giá USD/VND và lãi suất tiết kiệm ngân hàng hôm nay là bao nhiêu?"
    )
    assert is_out_of_vietnam_legal_scope(
        "Hôm nay thời tiết Hà Nội bao nhiêu độ và ngày mai có mưa không?"
    )

    assert not is_out_of_vietnam_legal_scope(
        "Người nước ngoài quá thời hạn tạm trú không tự nguyện xuất cảnh tại Việt Nam có bị buộc xuất cảnh không?"
    )
    assert not is_out_of_vietnam_legal_scope(
        "Điều ước quốc tế Việt Nam ký kết được áp dụng thế nào khi khác luật trong nước?"
    )
    assert not is_out_of_vietnam_legal_scope(
        "Cho bạn vay tiền lãi suất 30%/năm có vượt mức pháp luật cho phép không?"
    )
