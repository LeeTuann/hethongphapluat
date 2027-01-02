import re
import unicodedata

# Thử dùng pyvi nếu môi trường tùy chọn đã cài; fallback bộ tách từ ghép pháp lý thuần Python
try:
    from pyvi import ViTokenizer as _PyViTokenizer  # type: ignore
except Exception:
    _PyViTokenizer = None

# Danh sách cụm từ pháp lý tiếng Việt phổ biến cần giữ nguyên nghĩa khi BM25 chấm điểm
LEGAL_COMPOUNDS: tuple[str, ...] = (
    "giấy phép lái xe",
    "bằng lái xe",
    "nồng độ cồn",
    "đèn tín hiệu giao thông",
    "đèn tín hiệu",
    "vượt đèn đỏ",
    "tạm giữ phương tiện",
    "trừ điểm giấy phép lái xe",
    "tước quyền sử dụng giấy phép lái xe",
    "hình thức xử phạt bổ sung",
    "biện pháp khắc phục hậu quả",
    "vi phạm hành chính",
    "giao thông đường bộ",
    "xe mô tô",
    "xe gắn máy",
    "xe ô tô",
    "xe tải",
    "làn đường",
    "đi ngược chiều",
    "quá tốc độ",
    "mũ bảo hiểm",
    "đăng kiểm",
    "tai nạn giao thông",
    "phạt tiền",
    "hợp đồng lao động",
    "chấm dứt hợp đồng lao động",
    "thời hạn báo trước",
    "kỷ luật lao động",
    "tiền lương",
    "hợp đồng thử việc",
    "người lao động",
    "người sử dụng lao động",
    "làm thêm giờ",
    "lương tối thiểu",
    "trợ cấp thôi việc",
    "thử việc",
    "sa thải",
    "đơn phương chấm dứt",
    "bảo hiểm xã hội",
    "nghỉ thai sản",
    "nghỉ phép",
    "hết hiệu lực",
    "còn hiệu lực",
    "bộ luật hình sự",
    "giấy tờ",
    # Nhóm 1: Luật nền tảng & Nhà nước
    "hiến pháp",
    "tổ chức quốc hội",
    "quyền con người",
    "quyền công dân",
    "bộ máy nhà nước",
    "quản lý hành chính",
    "quyết định hành chính",
    "hành vi hành chính",
    "tổ chức chính phủ",
    # Nhóm 2: Luật Hình sự
    "trách nhiệm hình sự",
    "hình phạt tù",
    "cải tạo không giam giữ",
    "án treo",
    "tội phạm",
    "tình tiết giảm nhẹ",
    "tình tiết tăng nặng",
    "tuổi chịu trách nhiệm hình sự",
    # Nhóm 3: Luật Dân sự & Gia đình
    "bộ luật dân sự",
    "quyền sở hữu",
    "hợp đồng dân sự",
    "thừa kế",
    "di chúc",
    "bồi thường thiệt hại",
    "hôn nhân và gia đình",
    "kết hôn",
    "ly hôn đơn phương",
    "ly hôn thuận tình",
    "tài sản chung",
    "tài sản riêng",
    "quyền nuôi con",
    "cấp dưỡng",
    # Nhóm 4: Luật Kinh tế & Lao động
    "luật doanh nghiệp",
    "luật thương mại",
    "luật đầu tư",
    "luật quản lý thuế",
    "công ty cổ phần",
    "công ty trách nhiệm hữu hạn",
    "vốn điều lệ",
    "thuế thu nhập cá nhân",
    "thuế thu nhập doanh nghiệp",
    "thuế giá trị gia tăng",
    "hóa đơn điện tử",
    "kê khai thuế",
    "trốn thuế",
    "lãi suất",
    "vay tài sản",
    "đặt cọc",
    "khai thuế",
    "nộp thuế",
    "thương mại điện tử",
    "tách thửa",
    "chuyển nhượng quyền sử dụng đất",
    "buộc xuất cảnh",
    "gia hạn tạm trú",
    "thời hiệu xử phạt",
    "thời hiệu khởi kiện",
    "thời hiệu thừa kế",
    # Nhóm 5: Luật Tài nguyên & Giao thông
    "luật đất đai",
    "quyền sử dụng đất",
    "sổ đỏ",
    "giấy chứng nhận quyền sử dụng đất",
    "thu hồi đất",
    "đền bù giải phóng mặt bằng",
    "chuyển mục đích sử dụng đất",
    "bảo vệ môi trường",
    "đánh giá tác động môi trường",
    "chất thải nguy hại",
    "luật đường bộ",
    "an toàn giao thông đường bộ",
    # Nhóm 6: Luật Tố tụng
    "tố tụng hình sự",
    "tố tụng dân sự",
    "tố tụng hành chính",
    "khởi kiện",
    "tòa án nhân dân",
    "viện kiểm sát",
    "cơ quan điều tra",
    "truy tố",
    "xét xử sơ thẩm",
    "xét xử phúc thẩm",
    "kháng cáo",
    "kháng nghị",
    "thời hiệu khởi kiện",
    # Nhóm 7: Luật Quốc tế
    "công pháp quốc tế",
    "tư pháp quốc tế",
    "điều ước quốc tế",
    "thỏa thuận quốc tế",
    "yếu tố nước ngoài",
    "người nước ngoài",
    "thị thực",
    "xuất cảnh",
    "nhập cảnh",
    "cư trú",
    "dẫn độ",
    "tương trợ tư pháp",
    # Mở rộng Giai đoạn 2 phủ sâu cả 6 nhóm pháp luật Demo
    # Tài nguyên & Giao thông
    "lạng lách đánh võng",
    "chở quá số người",
    "chở quá tải",
    "sử dụng điện thoại khi lái xe",
    "gây ô nhiễm môi trường",
    "xả thải trái phép",
    "lấn chiếm đất đai",
    "chuyển nhượng quyền sử dụng đất",
    "cấp giấy chứng nhận quyền sử dụng đất",
    "tách thửa",
    # Dân sự & Gia đình
    "hợp đồng mua bán",
    "hợp đồng thuê nhà",
    "hợp đồng vay tài sản",
    "lãi suất cho vay",
    "thời hiệu thừa kế",
    "hàng thừa kế",
    "hòa giải tại tòa án",
    "bạo lực gia đình",
    "phạt vi phạm hợp đồng",
    "đặt cọc",
    # Hình sự
    "tội lừa đảo chiếm đoạt tài sản",
    "tội trộm cắp tài sản",
    "tội cố ý gây thương tích",
    "tội vi phạm quy định về tham gia giao thông đường bộ",
    "tội đánh bạc",
    "tội rửa tiền",
    "tội tham ô tài sản",
    "miễn trách nhiệm hình sự",
    "xóa án tích",
    "phòng vệ chính đáng",
    # Hành chính
    "xử phạt vi phạm hành chính",
    "thời hiệu xử phạt",
    "khiếu nại quyết định hành chính",
    "cưỡng chế thi hành",
    "tước quyền sử dụng giấy phép",
    "tịch thu tang vật",
    "công chức viên chức",
    # Thương mại (Kinh tế & Lao động)
    "bồi thường khi đơn phương chấm dứt",
    "bảo hiểm thất nghiệp",
    "thời giờ làm việc",
    "thời giờ nghỉ ngơi",
    "lương làm thêm giờ",
    "giao dịch thương mại điện tử",
    "sàn thương mại điện tử",
    "hợp đồng thương mại",
    "giải thể doanh nghiệp",
    "phá sản doanh nghiệp",
    "hoàn thuế",
    "khấu trừ thuế",
    # Quốc tế
    "quyền miễn trừ ngoại giao",
    "bảo hộ công dân",
    "thường trú",
    "tạm trú",
    "gia hạn thị thực",
    "trục xuất người nước ngoài",
    "công nhận và cho thi hành bản án",
)

STOPWORDS: frozenset[str] = frozenset(
    {
        "là",
        "và",
        "của",
        "cho",
        "với",
        "trong",
        "các",
        "những",
        "một",
        "được",
        "khi",
        "thì",
        "hay",
        "hoặc",
        "này",
        "đó",
        "ra",
        "sao",
        "thế",
        "nào",
        "bao",
        "nhiêu",
        "có",
        "bị",
        "tôi",
        "mình",
        "em",
        "anh",
        "chị",
        "hỏi",
        "về",
        "theo",
        "đối",
        "tại",
        "đến",
        "từ",
        "đã",
        "đang",
        "sẽ",
        "nếu",
        "mà",
        "vì",
        "bởi",
        "nhưng",
    }
)

NON_TOPICAL_COMPOUNDS: frozenset[str] = frozenset({"còn_hiệu_lực", "hết_hiệu_lực"})

# Các âm tiết / cụm từ hành chính xuất hiện ở hầu hết mọi văn bản pháp luật,
# không được tính làm bằng chứng khớp chủ đề độc lập trong bước rerank.
GENERIC_LEGAL_SYLLABLES: frozenset[str] = frozenset(
    {
        "không", "căn", "cứ", "căn_cứ", "quy", "định", "quy_định", "chế",
        "văn", "bản", "văn_bản", "mức", "độ", "mức_độ", "hành", "vi",
        "cá", "nhân", "tổ", "chức", "trường", "hợp", "áp", "dụng",
        "thực", "hiện", "thời", "hạn", "ngày", "tháng", "năm", "giờ",
        "việc", "làm", "công", "ty", "người", "bên", "phía", "lý", "do",
        "đúng", "chỉ", "trước", "sau", "trên", "dưới", "theo", "khác",
        "cụ", "thể", "liên", "quan", "phạm", "điều", "khoản", "chương",
        "mục", "luật", "nghị", "thông", "tư", "phần", "nội", "dung",
    }
)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    # Chuẩn hóa số thập phân kiểu Việt Nam (0,25 -> 0.25) để khớp linh hoạt BM25
    text = re.sub(r"(\d),(\d)", r"\1.\2", text)
    return re.sub(r"\s+", " ", text).strip()


def tokenize_vietnamese(text: str, drop_stopwords: bool = False) -> list[str]:
    norm = normalize_text(text)
    if not norm:
        return []

    if _PyViTokenizer is not None:
        segmented = _PyViTokenizer.tokenize(norm).lower()
    else:
        segmented = norm
        for phrase in sorted(LEGAL_COMPOUNDS, key=len, reverse=True):
            joined = phrase.replace(" ", "_")
            if phrase in segmented:
                segmented = segmented.replace(phrase, joined)

    # Giữ số hiệu điều luật dạng 168/2024, số thập phân 0.25 và từ có dấu tiếng Việt
    raw_tokens = re.findall(r"[0-9a-zà-ỹđ]+(?:[_/.\-][0-9a-zà-ỹđ]+)*", segmented)
    tokens: list[str] = []
    for tok in raw_tokens:
        tok = tok.strip(".,;:-_()[]{}")
        if not tok:
            continue
        if drop_stopwords and tok in STOPWORDS:
            continue
        tokens.append(tok)
        # Nếu là cụm từ ghép có dấu gạch dưới, thêm cả từ thành phần trọng yếu để tăng recall
        if "_" in tok:
            for part in tok.split("_"):
                if part and (not drop_stopwords or part not in STOPWORDS):
                    tokens.append(part)
    return tokens


def extract_article_refs(text: str) -> list[str]:
    """Trích xuất các tham chiếu dạng 'điều 7', 'điều 18' để tăng độ chính xác khớp exact."""
    norm = normalize_text(text)
    matches = re.findall(r"\bđiều\s+(\d+)\b", norm)
    return [f"Điều {m}" for m in dict.fromkeys(matches)]


def extract_legal_compounds(text: str) -> set[str]:
    """Trích xuất các cụm thuật ngữ pháp lý chuyên ngành có mặt trong văn bản (bỏ cụm trạng thái hiệu lực)."""
    norm = normalize_text(text)
    if not norm:
        return set()
    return {
        phrase.replace(" ", "_")
        for phrase in LEGAL_COMPOUNDS
        if phrase in norm
    } - NON_TOPICAL_COMPOUNDS


def extract_substantive_tokens(text: str) -> set[str]:
    """Lọc ra các token mang nội dung chuyên biệt, loại bỏ âm tiết hành chính chung chung và số nguyên trần."""
    tokens = tokenize_vietnamese(text, drop_stopwords=True)
    return {
        t
        for t in tokens
        if t not in GENERIC_LEGAL_SYLLABLES
        and t not in NON_TOPICAL_COMPOUNDS
        and not t.isdigit()
        and len(t) > 1
    }
