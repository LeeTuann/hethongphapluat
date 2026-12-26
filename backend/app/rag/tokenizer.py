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
