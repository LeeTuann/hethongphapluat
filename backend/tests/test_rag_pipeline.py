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
