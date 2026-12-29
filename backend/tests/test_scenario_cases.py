import asyncio
import json
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.db.store import MetadataStore
from app.rag.pipeline import LegalRAGPipeline
from app.schemas import ChatRequest, DocumentCreateMeta


def _make_traffic_only_pipeline(tmp_path: Path) -> LegalRAGPipeline:
    settings = Settings(
        sqlite_path=str(tmp_path / "traffic_cases.db"),
        vector_backend="memory",
        embedding_provider="local_hash",
        reranker_provider="lexical",
        llm_provider="mock",
    )
    store = MetadataStore(settings.resolve_sqlite_path())
    pipeline = LegalRAGPipeline(settings=settings, store=store)
    pipeline.seed_sample_documents()
    return pipeline


def _make_six_domain_pipeline(tmp_path: Path) -> LegalRAGPipeline:
    pipeline = _make_traffic_only_pipeline(tmp_path)
    docs = [
        (
            "44/VBHN-VPQH",
            "Luật Đất đai (Văn bản hợp nhất 2026)",
            "Văn bản hợp nhất",
            "tai_nguyen_giao_thong",
            "ldd_44.txt",
            "Chương III\nQUYỀN VÀ NGHĨA VỤ CỦA NGƯỜI SỬ DỤNG ĐẤT\n\n"
            "Điều 45. Điều kiện thực hiện quyền chuyển nhượng quyền sử dụng đất\n"
            "1. Người sử dụng đất được thực hiện quyền chuyển nhượng quyền sử dụng đất (sang tên sổ đỏ) "
            "khi có Giấy chứng nhận quyền sử dụng đất, đất không có tranh chấp, không bị kê biên và còn thời hạn sử dụng.\n\n"
            "Điều 220. Tách thửa đất, hợp thửa đất\n"
            "1. Việc tách thửa đất phải bảo đảm có lối đi, được kết nối với đường giao thông công cộng hiện có "
            "và đáp ứng diện tích tối thiểu theo quy định của Ủy ban nhân dân cấp tỉnh.\n",
        ),
        (
            "91/2015/QH13",
            "Bộ luật Dân sự 2015",
            "Luật",
            "dan_su",
            "blds_91.txt",
            "Chương XV\nHỢP ĐỒNG DÂN SỰ\n\n"
            "Điều 328. Đặt cọc\n"
            "1. Đặt cọc là việc một bên giao cho bên kia một khoản tiền hoặc tài sản trong một thời hạn để bảo đảm giao kết hoặc thực hiện hợp đồng.\n"
            "2. Nếu bên đặt cọc từ chối giao kết, thực hiện hợp đồng thì tài sản đặt cọc thuộc về bên nhận đặt cọc; "
            "nếu bên nhận đặt cọc từ chối thì phải trả lại tài sản đặt cọc và một khoản tiền tương đương giá trị tài sản đặt cọc (mất cọc, phạt cọc).\n\n"
            "Điều 468. Lãi suất hợp đồng vay tài sản\n"
            "1. Lãi suất vay do các bên thỏa thuận nhưng không được vượt quá 20%/năm của khoản tiền vay, trừ trường hợp luật khác có liên quan quy định khác.\n\n"
            "Điều 623. Thời hiệu thừa kế\n"
            "1. Thời hiệu để người thừa kế yêu cầu chia di sản là 30 năm đối với bất động sản, 10 năm đối với động sản kể từ thời điểm mở thừa kế.\n",
        ),
        (
            "121/VBHN-VPQH",
            "Luật Hôn nhân và Gia đình (Văn bản hợp nhất)",
            "Văn bản hợp nhất",
            "dan_su",
            "hngd_121.txt",
            "Chương IV\nCHẤM DỨT HÔN NHÂN\n\n"
            "Điều 56. Ly hôn theo yêu cầu của một bên\n"
            "1. Khi vợ hoặc chồng yêu cầu ly hôn đơn phương mà hòa giải tại Tòa án không thành thì Tòa án giải quyết cho ly hôn "
            "nếu có căn cứ về việc vợ, chồng có hành vi bạo lực gia đình hoặc vi phạm nghiêm trọng quyền, nghĩa vụ làm cho hôn nhân lâm vào tình trạng trầm trọng.\n\n"
            "Điều 59. Nguyên tắc giải quyết tài sản của vợ chồng khi ly hôn\n"
            "1. Tài sản chung của vợ chồng về nguyên tắc được chia đôi nhưng có tính đến công sức đóng góp và hoàn cảnh gia đình.\n",
        ),
        (
            "135/VBHN-VPQH",
            "Bộ luật Hình sự (Văn bản hợp nhất 2025)",
            "Văn bản hợp nhất",
            "hinh_su",
            "blhs_135.txt",
            "Chương XVI\nCÁC TỘI XÂM PHẠM SỞ HỮU\n\n"
            "Điều 174. Tội lừa đảo chiếm đoạt tài sản\n"
            "1. Người nào bằng thủ đoạn gian dối chiếm đoạt tài sản của người khác trị giá từ 2.000.000 đồng đến dưới 50.000.000 đồng "
            "thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.\n\n"
            "Điều 134. Tội cố ý gây thương tích hoặc gây tổn hại cho sức khỏe của người khác\n"
            "1. Người nào cố ý gây thương tích hoặc gây tổn hại cho sức khỏe của người khác mà tỷ lệ tổn thương cơ thể từ 11% đến 30% "
            "thì bị phạt cải tạo không giam giữ đến 03 năm hoặc phạt tù từ 06 tháng đến 03 năm.\n",
        ),
        (
            "171/2026/VBHN-LQ-VPQH",
            "Luật Xử lý vi phạm hành chính (Văn bản hợp nhất 2026)",
            "Văn bản hợp nhất",
            "hanh_chinh",
            "xlvphc_171.txt",
            "Chương I\nNHỮNG QUY ĐỊNH CHUNG\n\n"
            "Điều 6. Thời hiệu xử phạt vi phạm hành chính\n"
            "1. Thời hiệu xử phạt vi phạm hành chính là 01 năm, trừ các trường hợp về kế toán, thuế, đất đai, xây dựng là 02 năm.\n",
        ),
        (
            "13/VBHN-VPQH",
            "Luật Tố tụng hành chính (Văn bản hợp nhất 2026)",
            "Văn bản hợp nhất",
            "hanh_chinh",
            "tthc_13.txt",
            "Chương VIII\nKHỞI KIỆN, THỤ LÝ VỤ ÁN\n\n"
            "Điều 116. Thời hiệu khởi kiện quyết định hành chính\n"
            "1. Thời hiệu khởi kiện là 01 năm kể từ ngày nhận được hoặc biết được quyết định hành chính, hành vi hành chính.\n",
        ),
        (
            "18/VBHN-VPQH",
            "Bộ luật Lao động (Văn bản hợp nhất 2026)",
            "Văn bản hợp nhất",
            "thuong_mai_kinh_te",
            "blld_18.txt",
            "Chương III\nHỢP ĐỒNG LAO ĐỘNG\n\n"
            "Điều 17. Hành vi người sử dụng lao động không được làm khi giao kết, thực hiện hợp đồng lao động\n"
            "1. Giữ bản chính giấy tờ tùy thân, văn bằng, chứng chỉ của người lao động (giữ bằng gốc).\n\n"
            "Điều 36. Quyền đơn phương chấm dứt hợp đồng lao động của người sử dụng lao động\n"
            "1. Người sử dụng lao động có quyền đơn phương chấm dứt hợp đồng lao động khi người lao động thường xuyên không hoàn thành công việc "
            "được xác định theo tiêu chí đánh giá mức độ hoàn thành công việc trong quy chế của người sử dụng lao động.\n"
            "2. Khi đơn phương chấm dứt hợp đồng lao động phải báo trước ít nhất 45 ngày đối với hợp đồng lao động không xác định thời hạn.\n",
        ),
        (
            "108/2025/QH15",
            "Luật Quản lý thuế 2025",
            "Luật",
            "thuong_mai_kinh_te",
            "qlt_108.txt",
            "Chương IV\nKHAI THUẾ, TÍNH THUẾ\n\n"
            "Điều 42. Kê khai thuế đối với hoạt động thương mại điện tử\n"
            "1. Tổ chức, cá nhân có hoạt động kinh doanh bán hàng online trên sàn thương mại điện tử có nghĩa vụ kê khai thuế, nộp thuế giá trị gia tăng "
            "và thuế thu nhập cá nhân đầy đủ, đúng thời hạn theo quy định.\n",
        ),
        (
            "62/VBHN-VPQH",
            "Luật Nhập cảnh, xuất cảnh, quá cảnh, cư trú của người nước ngoài tại Việt Nam",
            "Văn bản hợp nhất",
            "quoc_te",
            "xnc_62.txt",
            "Chương II\nTHỊ THỰC VÀ TẠM TRÚ\n\n"
            "Điều 19. Gia hạn thị thực cho người nước ngoài\n"
            "1. Người nước ngoài đang tạm trú tại Việt Nam có nhu cầu gia hạn thị thực (visa) phải làm thủ tục đề nghị cơ quan quản lý xuất nhập cảnh xem xét trước khi hết hạn.\n\n"
            "Điều 44. Xử lý người nước ngoài cư trú quá thời hạn thị thực\n"
            "1. Người nước ngoài cư trú quá thời hạn thị thực, quá hạn tạm trú bị xử phạt vi phạm hành chính và có thể bị áp dụng biện pháp trục xuất người nước ngoài khỏi Việt Nam.\n",
        ),
    ]
    for so_hieu, ten, loai, domain, fname, text in docs:
        pipeline.ingest_text(
            fname,
            text,
            DocumentCreateMeta(
                so_hieu=so_hieu,
                ten_van_ban=ten,
                loai_van_ban=loai,
                linh_vuc=domain,
                trang_thai="con_hieu_luc",
                source_url="https://congbao.chinhphu.vn",
            ),
        )
    return pipeline


@pytest.mark.parametrize(
    "query,expected_dieu",
    [
        ("Theo Điều 7, hành vi vượt đèn đỏ khi đi xe mô tô bị phạt bao nhiêu tiền?", "Điều 7"),
        ("Xe mô tô có nồng độ cồn trên 0,4 mg/l khí thở bị phạt và tước GPLX thế nào?", "Điều 7"),
        ("Nồng độ cồn chưa vượt quá 0,25 mg/l khí thở khi lái xe máy phạt bao nhiêu?", "Điều 7"),
        ("Đi xe máy quên mang theo bằng lái xe phạt tiền từ bao nhiêu đến bao nhiêu?", "Điều 18"),
        ("Không có giấy phép lái xe hoặc GPLX bị trừ hết điểm có bị tạm giữ phương tiện không?", "Điều 18"),
        ("Tạm giữ phương tiện vi phạm nồng độ cồn tối đa bao nhiêu ngày làm việc?", "Điều 48"),
        ("Giấy phép lái xe có tổng cộng bao nhiêu điểm trong một năm?", "Điều 50"),
        ("Trong bảng tóm tắt, nồng độ cồn vượt quá 0,25 đến 0,4 mg/l bị trừ mấy điểm GPLX?", "Điều 50"),
    ],
)
def test_traffic_direct_and_quantitative_cases(tmp_path: Path, query: str, expected_dieu: str):
    pipeline = _make_traffic_only_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(ChatRequest(query=query, mode="hybrid", only_effective=True, top_k=5), log=False)
    )
    assert resp.refused is False
    assert all(c.so_hieu == "168/2024/NĐ-CP" for c in resp.citations)
    assert any(c.dieu == expected_dieu for c in resp.citations), (
        f"Expected {expected_dieu}, got {[(c.dieu, c.score) for c in resp.citations]}"
    )


@pytest.mark.parametrize(
    "query,expected_articles",
    [
        (
            "Đi xe máy vượt đèn đỏ và quên mang bằng lái thì mức phạt là bao nhiêu?",
            {"Điều 7", "Điều 18"},
        ),
        (
            "Uống rượu lái xe nồng độ cồn 0,3 mg/lít khí thở, đồng thời quên mang bằng lái thì có bị giữ xe không?",
            {"Điều 7", "Điều 18", "Điều 48"},
        ),
        (
            "Tôi đi xe máy vượt đèn đỏ, đo nồng độ cồn 0,35 mg/lít khí thở và chưa có bằng lái thì bị trừ mấy điểm, có tạm giữ phương tiện không?",
            {"Điều 7", "Điều 18", "Điều 48"},
        ),
        (
            "Không chấp hành đèn tín hiệu giao thông, đồng thời quên mang giấy phép lái xe và có nồng độ cồn trên 0,4 mg/lít khí thở bị xử lý thế nào?",
            {"Điều 7", "Điều 18", "Điều 48"},
        ),
        (
            "Tôi đi xe máy không đội mũ bảo hiểm, vượt đèn đỏ, đi ngược chiều, quên mang bằng lái và uống rượu lái xe nồng độ cồn 0,3 mg/lít khí thở, sau đó có bị giữ xe không?",
            {"Điều 7", "Điều 18", "Điều 48"},
        ),
    ],
)
def test_traffic_multi_aspect_scenarios(tmp_path: Path, query: str, expected_articles: set[str]):
    pipeline = _make_traffic_only_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(ChatRequest(query=query, mode="hybrid", only_effective=True, top_k=6), log=False)
    )
    assert resp.is_scenario is True
    assert resp.refused is False
    assert all(c.so_hieu != "100/2019/NĐ-CP" for c in resp.citations)
    found_articles = {c.dieu for c in resp.citations}
    assert expected_articles <= found_articles, f"Missing {expected_articles - found_articles}, got {found_articles}"


def test_effective_status_toggle_includes_expired_when_disabled(tmp_path: Path):
    pipeline = _make_traffic_only_pipeline(tmp_path)
    q = "So sánh quy định xử phạt vượt đèn đỏ trong Nghị định 100/2019/NĐ-CP hết hiệu lực?"
    resp_filtered = asyncio.run(
        pipeline.answer(ChatRequest(query=q, mode="hybrid", only_effective=True, top_k=5), log=False)
    )
    assert all(c.so_hieu != "100/2019/NĐ-CP" for c in resp_filtered.citations)

    resp_all = asyncio.run(
        pipeline.answer(ChatRequest(query=q, mode="hybrid", only_effective=False, top_k=5), log=False)
    )
    assert resp_all.refused is False
    assert any(c.so_hieu == "100/2019/NĐ-CP" for c in resp_all.citations)


@pytest.mark.parametrize(
    "query,domain,expected_so_hieu,expected_dieu",
    [
        (
            "Điều kiện chuyển nhượng quyền sử dụng đất sang tên sổ đỏ gồm những gì?",
            "tai_nguyen_giao_thong",
            "44/VBHN-VPQH",
            "Điều 45",
        ),
        (
            "Tách thửa đất cần bảo đảm điều kiện lối đi và diện tích tối thiểu thế nào?",
            "tai_nguyen_giao_thong",
            "44/VBHN-VPQH",
            "Điều 220",
        ),
        (
            "Bên nhận đặt cọc từ chối thực hiện hợp đồng thì xử lý mất cọc, phạt cọc thế nào?",
            "dan_su",
            "91/2015/QH13",
            "Điều 328",
        ),
        (
            "Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng quy định thế nào?",
            "dan_su",
            "121/VBHN-VPQH",
            "Điều 56",
        ),
        (
            "Tội lừa đảo chiếm đoạt tài sản từ 2 triệu đồng bị phạt tù bao nhiêu năm?",
            "hinh_su",
            "135/VBHN-VPQH",
            "Điều 174",
        ),
        (
            "Hành vi đánh người cố ý gây thương tích từ 11% đến 30% bị xử phạt hình sự thế nào?",
            "hinh_su",
            "135/VBHN-VPQH",
            "Điều 134",
        ),
        (
            "Thời hiệu xử phạt vi phạm hành chính thông thường là bao nhiêu năm?",
            "hanh_chinh",
            "171/2026/VBHN-LQ-VPQH",
            "Điều 6",
        ),
        (
            "Thời hiệu khởi kiện quyết định hành chính ra Tòa án là bao lâu?",
            "hanh_chinh",
            "13/VBHN-VPQH",
            "Điều 116",
        ),
        (
            'Công ty X đơn phương chấm dứt hợp đồng lao động không xác định thời hạn với lý do "không phù hợp văn hóa công ty" mà chỉ báo trước 3 ngày?',
            "thuong_mai_kinh_te",
            "18/VBHN-VPQH",
            "Điều 36",
        ),
        (
            "Bán hàng online trên sàn thương mại điện tử có phải kê khai thuế giá trị gia tăng không?",
            "thuong_mai_kinh_te",
            "108/2025/QH15",
            "Điều 42",
        ),
        (
            "Thủ tục gia hạn thị thực visa cho người nước ngoài đang tạm trú tại Việt Nam?",
            "quoc_te",
            "62/VBHN-VPQH",
            "Điều 19",
        ),
        (
            "Người nước ngoài cư trú quá thời hạn thị thực tạm trú có bị trục xuất không?",
            "quoc_te",
            "62/VBHN-VPQH",
            "Điều 44",
        ),
    ],
)
def test_six_domain_real_world_scenarios(
    tmp_path: Path, query: str, domain: str, expected_so_hieu: str, expected_dieu: str
):
    pipeline = _make_six_domain_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(
            ChatRequest(query=query, mode="hybrid", linh_vuc=domain, only_effective=True, top_k=5),
            log=False,
        )
    )
    assert resp.refused is False, f"Falsely refused [{domain}]: {query}"
    assert all(c.linh_vuc == domain for c in resp.citations)
    assert any(c.so_hieu == expected_so_hieu and c.dieu == expected_dieu for c in resp.citations), (
        f"Expected ({expected_so_hieu}, {expected_dieu}), got {[(c.so_hieu, c.dieu, c.score) for c in resp.citations]}"
    )


@pytest.mark.parametrize(
    "query",
    [
        "Điều 999 về thuế du hành vũ trụ quy định như thế nào?",
        "Hôm nay thời tiết Hà Nội bao nhiêu độ và ngày mai có mưa không?",
        "Công thức nấu phở bò Hà Nội chuẩn vị tại nhà gồm những nguyên liệu gì?",
        "Tỷ giá USD/VND và lãi suất tiết kiệm ngân hàng hôm nay là bao nhiêu?",
        "Thủ tục ly hôn đơn phương và chia tài sản chung vợ chồng quy định thế nào?",
        "Tội lừa đảo chiếm đoạt tài sản trị giá 10 triệu đồng bị phạt tù mấy năm?",
        "Người sử dụng lao động đơn phương chấm dứt hợp đồng lao động cần báo trước bao nhiêu ngày?",
        "Thủ tục sang tên sổ đỏ tách thửa đất ở đô thị mất bao lâu?",
        "Người nước ngoài quá hạn visa tạm trú tại Việt Nam có bị trục xuất không?",
        "Quy định bồi thường thiệt hại ngoài hợp đồng do chó cắn người qua đường?",
    ],
)
def test_adversarial_and_out_of_scope_refusals(tmp_path: Path, query: str):
    pipeline = _make_traffic_only_pipeline(tmp_path)
    resp = asyncio.run(
        pipeline.answer(ChatRequest(query=query, mode="hybrid", only_effective=True, top_k=5), log=False)
    )
    assert resp.refused is True, f"Should refuse out-of-scope query: {query} -> {[(c.so_hieu, c.dieu, c.score) for c in resp.citations]}"
    assert resp.citations == []


def test_golden_scenarios_dataset_schema_is_valid():
    dataset_path = PROJECT_ROOT / "data" / "eval" / "golden_dataset.scenarios.json"
    assert dataset_path.exists()
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert len(data) == 60
    ids = [item["id"] for item in data]
    assert len(set(ids)) == 60

    categories = {item["category"] for item in data}
    assert categories == {
        "direct_article",
        "paraphrase",
        "multi_aspect_scenario",
        "table_lookup",
        "effective_filter",
        "out_of_scope",
    }
    valid_domains = {
        "tai_nguyen_giao_thong",
        "dan_su",
        "hinh_su",
        "hanh_chinh",
        "thuong_mai_kinh_te",
        "quoc_te",
        "",
    }
    for item in data:
        assert item["question"].strip()
        assert item["domain"] in valid_domains
        assert isinstance(item["should_refuse"], bool)
        assert isinstance(item["expected_doc_so_hieu"], list)
        assert isinstance(item["expected_articles"], list)
        if item["should_refuse"]:
            assert item["category"] == "out_of_scope"
            assert item["expected_articles"] == []
        else:
            assert item["expected_doc_so_hieu"]
