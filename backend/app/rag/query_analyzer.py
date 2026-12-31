import json
import logging
import re

from app.config import Settings
from app.rag.retry import call_with_retry
from app.rag.tokenizer import (
    extract_legal_compounds,
    extract_substantive_tokens,
    normalize_text,
)

logger = logging.getLogger(__name__)

# Ánh xạ thuật ngữ đời thường sang thuật ngữ pháp lý Việt Nam (phục vụ offline & query expansion)
COLLOQUIAL_TO_LEGAL: list[tuple[str, str]] = [
    ("vượt đèn đỏ", "không chấp hành hiệu lệnh của đèn tín hiệu giao thông"),
    ("quên bằng lái", "không mang theo giấy phép lái xe"),
    ("quên mang bằng lái", "không mang theo giấy phép lái xe"),
    ("không có bằng lái", "không có giấy phép lái xe"),
    ("bằng lái", "giấy phép lái xe"),
    ("giữ xe", "tạm giữ phương tiện vi phạm hành chính"),
    ("xe máy", "xe mô tô"),
    ("ô tô", "xe ô tô và các loại xe tương tự xe ô tô"),
    ("uống rượu lái xe", "trong máu hoặc hơi thở có nồng độ cồn"),
    ("uống bia lái xe", "trong máu hoặc hơi thở có nồng độ cồn"),
    ("nồng độ cồn", "trong máu hoặc hơi thở có nồng độ cồn"),
    ("trừ điểm", "trừ điểm và phục hồi điểm giấy phép lái xe"),
    ("tước bằng", "tước quyền sử dụng giấy phép lái xe"),
    ("đi ngược chiều", "đi ngược chiều của đường một chiều"),
    ("lấn làn", "đi không đúng phần đường hoặc làn đường quy định"),
    ("quá tốc độ", "chạy quá tốc độ quy định"),
    ("không đội mũ bảo hiểm", "không đội mũ bảo hiểm cho người đi mô tô xe máy"),
    ("hết đăng kiểm", "giấy chứng nhận kiểm định an toàn kỹ thuật và bảo vệ môi trường"),
    ("gây tai nạn", "gây tai nạn giao thông"),
    ("đuổi việc", "đơn phương chấm dứt hợp đồng lao động"),
    ("sa thải", "xử lý kỷ luật lao động sa thải"),
    ("tăng ca", "làm thêm giờ tiền lương làm thêm giờ"),
    ("giữ bằng gốc", "giữ bản chính văn bằng chứng chỉ của người lao động"),
    ("nghỉ đẻ", "nghỉ thai sản chế độ thai sản"),
    ("trợ cấp thôi việc", "trợ cấp thôi việc chấm dứt hợp đồng lao động"),
    # Nhóm nền tảng, hình sự, dân sự - gia đình, kinh tế, đất đai, tố tụng, quốc tế
    ("sổ đỏ", "giấy chứng nhận quyền sử dụng đất quyền sở hữu tài sản gắn liền với đất"),
    ("giải tỏa", "thu hồi đất bồi thường hỗ trợ tái định cư"),
    ("bị kiện", "khởi kiện giải quyết tranh chấp tại tòa án nhân dân"),
    ("kiện ra tòa", "thời hiệu khởi kiện thủ tục tố tụng tại tòa án"),
    ("ly dị", "ly hôn thuận tình ly hôn đơn phương chia tài sản chung"),
    ("chia thừa kế", "thừa kế theo di chúc thừa kế theo pháp luật"),
    ("lập công ty", "thành lập doanh nghiệp đăng ký doanh nghiệp vốn điều lệ"),
    ("nợ thuế", "nghĩa vụ nộp thuế cưỡng chế thi hành quyết định hành chính về thuế"),
    ("ở tù", "hình phạt tù có thời hạn trách nhiệm hình sự"),
    ("xả rác", "hành vi gây ô nhiễm môi trường bảo vệ môi trường"),
    ("xin visa", "cấp thị thực xuất cảnh nhập cảnh cư trú của người nước ngoài"),
    ("hiệp định", "điều ước quốc tế thỏa thuận quốc tế"),
    # Mở rộng Giai đoạn 2: văn nói -> thuật ngữ pháp lý cho cả 6 nhóm luật
    ("dùng điện thoại khi lái xe", "sử dụng điện thoại thiết bị điện tử khác khi điều khiển xe"),
    ("kẹp 3", "chở quá số người quy định"),
    ("không xi nhan", "chuyển hướng không có tín hiệu báo hướng rẽ"),
    ("vượt ẩu", "vượt xe trong những trường hợp không được vượt"),
    ("không gương", "không có gương chiếu hậu bên trái người điều khiển"),
    ("lạng lách", "lạng lách đánh võng trên đường bộ"),
    ("đổi bằng lái", "cấp đổi giấy phép lái xe"),
    ("phục hồi điểm", "phục hồi điểm giấy phép lái xe"),
    ("sang tên sổ đỏ", "chuyển nhượng quyền sử dụng đất đăng ký biến động đất đai"),
    ("tách sổ đỏ", "tách thửa hợp thửa đất"),
    ("lấn đất", "lấn chiếm đất đai xử phạt vi phạm hành chính về đất đai"),
    ("bùng nợ", "vi phạm nghĩa vụ trả nợ hợp đồng vay tài sản"),
    ("mất cọc", "đặt cọc bảo đảm thực hiện nghĩa vụ dân sự"),
    ("đòi bồi thường", "trách nhiệm bồi thường thiệt hại ngoài hợp đồng"),
    ("tranh chấp nuôi con", "quyền nuôi con sau khi ly hôn nghĩa vụ cấp dưỡng"),
    ("lừa đảo", "tội lừa đảo chiếm đoạt tài sản trách nhiệm hình sự"),
    ("đánh người", "tội cố ý gây thương tích hoặc gây tổn hại cho sức khỏe"),
    ("ăn trộm", "tội trộm cắp tài sản trách nhiệm hình sự"),
    ("bị án treo", "án treo thời gian thử thách trách nhiệm hình sự"),
    ("kiện quyết định xử phạt", "khiếu nại khởi kiện quyết định hành chính tố tụng hành chính"),
    ("hết hạn xử phạt", "thời hiệu xử phạt vi phạm hành chính"),
    ("nghỉ việc không báo trước", "người lao động đơn phương chấm dứt hợp đồng lao động thời hạn báo trước"),
    ("quỵt lương", "người sử dụng lao động trả lương chậm không trả đủ tiền lương"),
    ("bán hàng online", "hoạt động thương mại điện tử nghĩa vụ kê khai nộp thuế"),
    ("đóng cửa công ty", "giải thể doanh nghiệp chấm dứt hoạt động kinh doanh"),
    ("quá hạn visa", "người nước ngoài cư trú quá thời hạn thị thực tạm trú"),
    ("kết hôn với người nước ngoài", "kết hôn có yếu tố nước ngoài tư pháp quốc tế"),
]

MULTI_CLAUSE_MARKERS: tuple[str, ...] = (
    " và ",
    " đồng thời ",
    " ngoài ra ",
    " vừa ",
    " bên cạnh đó ",
    " có bị ",
    " thì bị ",
    ",",
    ";",
)

_VEHICLE_CONTEXT_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("xe máy", "xe mô tô", "mô tô", "xe gắn máy", "xe tay ga"), "xe mô tô"),
    (("xe ô tô", "ô tô", "xe hơi", "xe tải", "xe khách"), "xe ô tô"),
    (("xe đạp", "xe đạp máy", "xe thô sơ"), "xe đạp xe thô sơ"),
)

_PENALTY_QUERY_HINTS: tuple[str, ...] = (
    "bị phạt",
    "phạt sao",
    "phạt bao nhiêu",
    "mức phạt",
    "xử phạt",
    "xử lý sao",
)

_ALL_VEHICLE_MARKERS: tuple[str, ...] = tuple(
    marker for markers, _ in _VEHICLE_CONTEXT_RULES for marker in markers
)

_VEHICLE_DEPENDENT_VIOLATION_HINTS: tuple[str, ...] = (
    "nồng độ cồn",
    "vượt đèn",
    "đèn tín hiệu",
    "quá tốc độ",
    "tốc độ",
    "ngược chiều",
    "lấn làn",
    "làn đường",
    "mũ bảo hiểm",
    "bằng lái",
    "giấy phép lái xe",
    "xi nhan",
    "chuyển hướng",
    "điện thoại",
    "lạng lách",
    "kẹp 3",
    "quá số người",
    "vượt ẩu",
)


_VN_LEGAL_CONTEXT_MARKERS: tuple[str, ...] = (
    "việt nam",
    "điều ước quốc tế",
    "tư pháp quốc tế",
    "nhập cảnh",
    "xuất cảnh",
    "tạm trú",
    "thị thực",
)

_FOREIGN_JURISDICTION_MARKERS: tuple[str, ...] = (
    "tại hoa kỳ",
    "ở hoa kỳ",
    "luật mỹ",
    "uspto",
    "tại đức",
    "ở đức",
    "autobahn",
    "tại canada",
    "ở canada",
    "express entry",
    "tại nhật bản",
    "tại hàn quốc",
    "tại anh",
    "tại pháp",
    "tại úc",
    "tại singapore",
    "luật trung quốc",
)

_STATUTE_MARKERS: tuple[str, ...] = (
    "bộ luật",
    "luật ",
    "nghị định",
    "thông tư",
    "điều ",
)

_NON_LEGAL_REALTIME_MARKERS: tuple[str, ...] = (
    "thời tiết",
    "tỷ giá",
    "usd/vnd",
    "giá vàng hôm nay",
    "lãi suất tiết kiệm",
    "mua cổ phiếu",
    "lịch thi đấu",
    "công thức nấu",
    "đoạn thơ",
    "làm thơ",
    "thuốc kháng sinh",
    "thuế du hành vũ trụ",
    "sao hỏa",
)


def is_out_of_vietnam_legal_scope(query: str) -> bool:
    """
    Chốt chặn tầng 1 cho truy vấn ngoài phạm vi pháp luật Việt Nam:
    - Quy định của quốc gia khác không gắn bối cảnh pháp luật Việt Nam.
    - Thông tin thời gian thực / đời sống / giải trí / y tế không phải tra cứu văn bản luật.
    """
    norm = normalize_text(query)
    if not norm:
        return False
    has_vn_context = any(m in norm for m in _VN_LEGAL_CONTEXT_MARKERS)
    if any(m in norm for m in _FOREIGN_JURISDICTION_MARKERS) and not has_vn_context:
        return True
    if any(m in norm for m in _NON_LEGAL_REALTIME_MARKERS):
        is_explicit_vn_statute = (
            any(m in norm for m in _STATUTE_MARKERS)
            and "thuế du hành vũ trụ" not in norm
            and "sao hỏa" not in norm
        )
        if not is_explicit_vn_statute:
            return True
    return False


def expand_legal_terms(text: str) -> str:
    norm = normalize_text(text)
    additions: list[str] = []
    for colloquial, legal in COLLOQUIAL_TO_LEGAL:
        if colloquial in norm and legal not in norm:
            additions.append(legal)
    if not additions:
        return text.strip()
    return f"{text.strip()} ({'; '.join(additions)})"


class QueryAnalyzer:
    """
    Query Router + Query Decomposition cho câu hỏi tình huống pháp lý phức tạp.
    - Câu hỏi ngắn, 1 ý -> đi thẳng vào Hybrid Search.
    - Tình huống dài/đa hành vi -> tách thành các truy vấn con đã chuẩn hóa thuật ngữ luật.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._clients: list = []
        self._active_key_idx = 0
        if settings.query_decompose_use_llm and settings.llm_provider == "gemini":
            api_keys = settings.get_gemini_api_keys()
            if api_keys:
                try:
                    from google import genai
                    from google.genai import types

                    timeout_ms = int(max(5.0, float(settings.llm_timeout_seconds)) * 1000)
                    http_opts = types.HttpOptions(timeout=timeout_ms)
                    self._clients = [
                        genai.Client(api_key=key, http_options=http_opts) for key in api_keys
                    ]
                except Exception as exc:
                    logger.warning("Không khởi tạo được Gemini client cho QueryAnalyzer: %s", exc)

    def is_scenario_query(self, query: str) -> bool:
        norm = f" {normalize_text(query)} "
        hit_count = sum(1 for col, _ in COLLOQUIAL_TO_LEGAL if col in norm)
        marker_count = sum(1 for m in MULTI_CLAUSE_MARKERS if m in norm)
        return len(norm) >= 85 or hit_count >= 2 or marker_count >= 2

    def _heuristic_decompose(self, query: str) -> list[str]:
        parts = re.split(
            r"(?<!\d),(?!\d)|[;?]|\bvà\b|\bđồng thời\b|\bngoài ra\b|\bchưa kể\b|\bsau đó\b",
            query,
            flags=re.IGNORECASE,
        )
        sub_queries: list[str] = []

        for raw in parts:
            cleaned = raw.strip(" .?!-")
            if len(cleaned) < 8:
                continue
            # Gom các ánh xạ thuật ngữ không trùng lặp thành 1 truy vấn con/mệnh đề để không tràn slot
            norm = normalize_text(cleaned)
            matched_legals: list[str] = []
            for col, legal in sorted(
                COLLOQUIAL_TO_LEGAL, key=lambda kv: len(kv[0]), reverse=True
            ):
                if col in norm and not any(legal in prev for prev in matched_legals):
                    matched_legals.append(legal)
            if matched_legals:
                candidate = f"{cleaned} {' '.join(matched_legals[:2])}".strip()
                sub_queries.append(candidate)
            else:
                sub_queries.append(expand_legal_terms(cleaned))

        # Kiểm tra nếu câu hỏi có các hành vi bị gộp chung trong 1 mệnh đề
        full_norm = normalize_text(query)
        for col, legal in COLLOQUIAL_TO_LEGAL:
            if col in full_norm:
                mapped = f"{col} {legal}"
                if not any(legal in sq.lower() for sq in sub_queries):
                    sub_queries.append(mapped)

        if not sub_queries:
            return [expand_legal_terms(query)]

        # Loại trùng không phân biệt hoa/thường nhưng vẫn giữ nguyên thứ tự ưu tiên
        deduped: list[str] = []
        seen: set[str] = set()
        for sq in sub_queries:
            key = normalize_text(sq)
            if key and key not in seen:
                seen.add(key)
                deduped.append(sq)
        sub_queries = deduped

        # Neo ngữ cảnh pháp lý chính cho các mệnh đề con quá ngắn/phụ thuộc (vd: "chỉ báo trước 3 ngày")
        primary_compounds = [c.replace("_", " ") for c in sorted(extract_legal_compounds(query))]
        if primary_compounds:
            anchor = "; ".join(primary_compounds[:2])
            anchored: list[str] = []
            for sq in sub_queries:
                if not extract_legal_compounds(sq) and len(extract_substantive_tokens(sq)) < 3:
                    anchored.append(f"{sq} ({anchor})")
                else:
                    anchored.append(sq)
            sub_queries = anchored

        # Kế thừa loại phương tiện duy nhất từ câu hỏi gốc cho các ý hành vi phụ thuộc phương tiện
        matched_vehicle_anchors = [
            anchor
            for markers, anchor in _VEHICLE_CONTEXT_RULES
            if any(m in full_norm for m in markers)
        ]
        if len(matched_vehicle_anchors) == 1:
            vehicle_anchor = matched_vehicle_anchors[0]
            enriched: list[str] = []
            for sq in sub_queries:
                sq_norm = normalize_text(sq)
                has_vehicle = any(m in sq_norm for m in _ALL_VEHICLE_MARKERS)
                needs_vehicle = any(h in sq_norm for h in _VEHICLE_DEPENDENT_VIOLATION_HINTS)
                if needs_vehicle and not has_vehicle:
                    enriched.append(f"{sq} {vehicle_anchor}")
                else:
                    enriched.append(sq)
            sub_queries = enriched

        if any(h in full_norm for h in _PENALTY_QUERY_HINTS):
            with_penalty: list[str] = []
            for sq in sub_queries:
                sq_norm = normalize_text(sq)
                needs_penalty = any(h in sq_norm for h in _VEHICLE_DEPENDENT_VIOLATION_HINTS)
                if needs_penalty and "phạt" not in sq_norm and "tạm giữ" not in sq_norm:
                    with_penalty.append(f"{sq} xử phạt phạt tiền")
                else:
                    with_penalty.append(sq)
            sub_queries = with_penalty

        return sub_queries[:6]

    def analyze(self, query: str) -> tuple[bool, list[str]]:
        if not self.is_scenario_query(query):
            return False, [expand_legal_terms(query)]

        if self.settings.query_decompose_use_llm and self._clients:
            from google.genai import types

            prompt = (
                "Bạn là chuyên gia phân tích tình huống pháp luật Việt Nam.\n"
                "Hãy tách tình huống sau thành 2-5 truy vấn con ngắn gọn, mỗi truy vấn tương ứng "
                "một hành vi/vấn đề pháp lý và sử dụng thuật ngữ chuẩn trong văn bản luật Việt Nam.\n"
                "Chỉ trả về JSON array các chuỗi, không thêm giải thích.\n\n"
                f"Tình huống: {query}"
            )
            models: list[str] = [self.settings.gemini_model]
            fb = self.settings.gemini_fallback_model.strip()
            if fb and fb not in models:
                models.append(fb)

            n_clients = len(self._clients)
            for model_name in models:
                for offset in range(n_clients):
                    idx = (self._active_key_idx + offset) % n_clients
                    client = self._clients[idx]
                    try:
                        resp = call_with_retry(
                            lambda c=client, m=model_name: c.models.generate_content(
                                model=m,
                                contents=prompt,
                                config=types.GenerateContentConfig(temperature=0.0),
                            ),
                            max_retries=1 if (n_clients > 1 or len(models) > 1) else self.settings.api_max_retries,
                            base_delay=self.settings.api_retry_base_delay,
                            label=f"gemini.query_decompose[{model_name}/key#{idx + 1}]",
                        )
                        self._active_key_idx = idx
                        text = (resp.text or "").strip()
                        text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
                        parsed = json.loads(text)
                        if isinstance(parsed, list):
                            cleaned = [str(x).strip() for x in parsed if str(x).strip()]
                            if cleaned:
                                return True, cleaned[:5]
                    except Exception as exc:
                        logger.warning(
                            "Gemini decompose lỗi (%s, key #%d: %s), thử phương án kế tiếp.",
                            model_name,
                            idx + 1,
                            exc,
                        )

        return True, self._heuristic_decompose(query)
