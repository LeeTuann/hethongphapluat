from dataclasses import dataclass
import ipaddress
import re
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import httpx
from lxml import html as lxml_html

from app.rag.parser import extract_text_from_bytes

ALLOWLIST_DOMAINS: tuple[str, ...] = (
    "chinhphu.vn",
    "cdnchinhphu.vn",
    "vbpl.vn",
    "quochoi.vn",
)

_USER_AGENT = "Mozilla/5.0 (compatible; VNLegalHybridRAG/1.0; +https://github.com/LeeTuann/hethongphapluat)"

_SO_HIEU_RE = re.compile(
    r"\b(\d+(?:/\d{4})?/VBHN-[A-ZĐ0-9-]+|"
    r"\d+/\d{4}/(?:QH\d+|NĐ-CP|TT-[A-ZĐ0-9]+|TTLT-[A-ZĐ0-9-]+|QĐ-[A-ZĐ0-9]+|NQ-[A-ZĐ0-9]+|L-CTN))\b",
    re.IGNORECASE,
)
_DATE_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b")
_ARTICLE_HEADING_RE = re.compile(r"(?im)^\s*Điều\s+\d+\b")
_DIRECT_EXTS = {".pdf", ".docx", ".txt", ".md"}
_BLOCK_TAGS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "tr"}
_CONTENT_XPATHS = (
    "//div[contains(@class,'toanvancontent')]",
    "//div[@id='toanvancontent']",
    "//div[contains(@class,'fulltext')]",
    "//div[@id='block_detail']",
    "//article",
)
_CDN_FILE_URL_RE = re.compile(
    r"https://(?:congbaocdn\.chinhphu\.vn/CongBaoCP/VanBan/[^\s\"'<>]+|"
    r"(?:congbaocdn\.chinhphu\.vn|datafiles\.chinhphu\.vn)/[^\s\"'<>]+\.(?:pdf|docx))",
    re.IGNORECASE,
)
_BAN_HANH_PREFIX_RE = re.compile(
    r"^\s*Ban\s+hành\s*:.*?(?:Hiệu\s+lực\s*:.*?)?(?=\b(?:Văn\s+bản\s+hợp\s+nhất|Luật|Bộ\s+luật|Nghị\s+định|Thông\s+tư|Quyết\s+định|Nghị\s+quyết)\b)",
    re.IGNORECASE,
)


@dataclass
class FetchedLegalDocument:
    filename: str
    text: str
    source_url: str
    so_hieu: str = ""
    ten_van_ban: str = ""
    loai_van_ban: str = ""
    ngay_ban_hanh: str = ""
    ngay_hieu_luc: str = ""


def _create_http_client() -> httpx.Client:
    """Tạo httpx.Client có timeout hợp lý; tách riêng để dễ mock trong unit test."""
    return httpx.Client(
        timeout=httpx.Timeout(30.0, connect=10.0),
        headers={"User-Agent": _USER_AGENT},
        follow_redirects=False,
    )


def validate_official_legal_url(url: str) -> str:
    """
    Kiểm tra URL thuộc danh sách cổng thông tin pháp luật chính thống của Nhà nước
    và chặn tuyệt đối SSRF (IP private/loopback/link-local hoặc domain thương mại).
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("[BR-legal-rag-007] URL văn bản pháp luật không được để trống.")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError(
            "[BR-legal-rag-007] Chỉ hỗ trợ giao thức http:// hoặc https:// cho nguồn văn bản pháp luật."
        )

    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise ValueError("[BR-legal-rag-007] URL không hợp lệ (thiếu tên miền).")

    # Chặn mọi IP literal (bao gồm localhost IP, private IP, metadata cloud IP)
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError(
            "[BR-legal-rag-007] Không cho phép truy cập trực tiếp địa chỉ IP. "
            "Chỉ cho phép cổng thông tin pháp luật chính thống (chinhphu.vn, congbao.chinhphu.vn, vanban.chinhphu.vn, vbpl.vn, quochoi.vn)."
        )

    allowed = any(host == d or host.endswith(f".{d}") for d in ALLOWLIST_DOMAINS)
    if not allowed:
        raise ValueError(
            "[BR-legal-rag-007] Chỉ cho phép nạp văn bản từ các cổng thông tin pháp luật chính thống "
            "của Nhà nước (chinhphu.vn, congbao.chinhphu.vn, vanban.chinhphu.vn, vbpl.vn, quochoi.vn)."
        )
    return cleaned


def _normalize_date(raw: str) -> str:
    match = _DATE_RE.search(raw or "")
    if not match:
        return ""
    day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
    if not (1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= 31):
        return ""
    return f"{year:04d}-{month:02d}-{day:02d}"


def _infer_doc_type(so_hieu: str, title: str) -> str:
    combined = f"{so_hieu} {title}".lower()
    if "/vbhn" in combined or "văn bản hợp nhất" in combined:
        return "Văn bản hợp nhất"
    if "hiến pháp" in combined or so_hieu.upper().startswith("HP-"):
        return "Hiến pháp"
    if "bộ luật" in combined:
        return "Bộ luật"
    if "/qh" in combined or combined.strip().startswith("luật"):
        return "Luật"
    if "/nđ-cp" in combined or "/nd-cp" in combined or "nghị định" in combined:
        return "Nghị định"
    if "/tt-" in combined or "/ttlt-" in combined or "thông tư" in combined:
        return "Thông tư"
    if "/qđ-" in combined or "/qd-" in combined or "quyết định" in combined:
        return "Quyết định"
    if "/nq-" in combined or "nghị quyết" in combined:
        return "Nghị quyết"
    return "Nghị định"


def _clean_whitespace_line(text: str) -> str:
    return re.sub(r"[ \t\r\f\v]+", " ", text or "").strip()


def _html_table_to_markdown(table_el) -> str:
    rows: list[list[str]] = []
    for tr in table_el.xpath(".//tr"):
        cells = [_clean_whitespace_line(cell.text_content()) for cell in tr.xpath("./th|./td")]
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    col_count = max(len(r) for r in rows)
    normalized = [r + [""] * (col_count - len(r)) for r in rows]
    header = "| " + " | ".join(normalized[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(r) + " |" for r in normalized[1:]]
    return "\n".join([header, separator, *body])


def _extract_html_element_text(container) -> str:
    """Chuyển DOM HTML pháp luật sang văn bản sạch, bảo toàn ranh giới dòng và bảng Markdown."""
    blocks: list[str] = []

    def walk(node) -> None:
        tag = node.tag.lower() if isinstance(node.tag, str) else ""
        if tag in {"script", "style", "noscript"}:
            return
        if tag == "table":
            md = _html_table_to_markdown(node)
            if md:
                blocks.append(md)
            return

        has_block_child = any(
            isinstance(child.tag, str)
            and (child.tag.lower() in _BLOCK_TAGS or child.tag.lower() == "table")
            for child in node
        )
        if not has_block_child and tag in _BLOCK_TAGS:
            # Xử lý <br> bên trong đoạn văn
            parts: list[str] = []
            if node.text:
                parts.append(node.text)
            for child in node:
                ctag = child.tag.lower() if isinstance(child.tag, str) else ""
                if ctag == "br":
                    parts.append("\n")
                else:
                    parts.append(child.text_content() or "")
                if child.tail:
                    parts.append(child.tail)
            for raw_line in "".join(parts).splitlines():
                line = _clean_whitespace_line(raw_line)
                if line:
                    blocks.append(line)
            return

        for child in node:
            walk(child)

    walk(container)
    return "\n\n".join(blocks).strip()


def _safe_filename_from_url(url: str, fallback: str = "official_document.txt") -> str:
    path = unquote(urlparse(url).path or "")
    name = Path(path).name.strip()
    if not name:
        return fallback
    sanitized = re.sub(r"[^a-zA-Z0-9._-]+", "_", name)
    return sanitized[:120] or fallback


def _safe_get_bytes(
    client: httpx.Client,
    url: str,
    max_bytes: int,
    max_redirects: int = 5,
) -> tuple[str, str, bytes]:
    current = validate_official_legal_url(url)
    for _ in range(max_redirects + 1):
        with client.stream("GET", current) as resp:
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("location", "").strip()
                if not location:
                    raise ValueError(f"Chuyển hướng HTTP {resp.status_code} thiếu header Location từ {current}.")
                current = validate_official_legal_url(urljoin(current, location))
                continue
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "").lower()
            chunks: list[bytes] = []
            total = 0
            for chunk in resp.iter_bytes():
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(
                        f"Dung lượng tài liệu từ URL vượt quá giới hạn cho phép ({max_bytes // (1024 * 1024)} MB)."
                    )
                chunks.append(chunk)
            return current, content_type, b"".join(chunks)
    raise ValueError("Quá nhiều lần chuyển hướng HTTP khi tải văn bản từ URL.")


def _extract_metadata_from_text(text: str) -> tuple[str, str, str]:
    """Tự suy luận (so_hieu, ten_van_ban, loai_van_ban) từ phần mở đầu của văn bản pháp luật."""
    head = (text or "")[:3000]
    so_hieu_match = _SO_HIEU_RE.search(head)
    so_hieu = so_hieu_match.group(1).upper() if so_hieu_match else ""
    if not so_hieu and "HIẾN PHÁP" in head.upper() and "2013" in head:
        so_hieu = "HP-2013"

    lines = [_clean_whitespace_line(ln) for ln in head.splitlines() if _clean_whitespace_line(ln)]
    title_parts: list[str] = []
    collecting = False
    for ln in lines:
        upper = ln.upper()
        if not collecting and re.match(
            r"^(?:VĂN BẢN HỢP NHẤT|LUẬT|BỘ LUẬT|NGHỊ ĐỊNH|THÔNG TƯ|QUYẾT ĐỊNH|NGHỊ QUYẾT)\b",
            upper,
        ):
            collecting = True
            title_parts.append(ln)
            continue
        if collecting:
            if upper.startswith(("CĂN CỨ ", "ĐIỀU 1", "CHƯƠNG I", "PHẦN ")):
                break
            if len(title_parts) >= 4 or len(" ".join(title_parts)) >= 220:
                break
            title_parts.append(ln)

    ten_van_ban = " ".join(title_parts).strip()
    loai_van_ban = _infer_doc_type(so_hieu, ten_van_ban)
    return so_hieu, ten_van_ban, loai_van_ban


def _extract_metadata_from_html(tree, raw_html: str) -> dict[str, str]:
    so_hieu = ""
    ten_van_ban = ""
    ngay_ban_hanh = ""
    ngay_hieu_luc = ""

    # 1. Lấy từ thẻ metadata trên CongBao / VBPL / VanBanChinhPhu
    for el in tree.xpath("//span[contains(@class,'child-value')]"):
        candidate = _clean_whitespace_line(el.text_content())
        m = _SO_HIEU_RE.search(candidate)
        if m:
            so_hieu = m.group(1).upper()
            break

    # Quét bảng chi tiết văn bản (vanban.chinhphu.vn / vbpl.vn)
    for row in tree.xpath("//table//tr"):
        row_text = _clean_whitespace_line(row.text_content())
        if not so_hieu and ("Số ký hiệu" in row_text or "Số hiệu" in row_text):
            m = _SO_HIEU_RE.search(row_text)
            if m:
                so_hieu = m.group(1).upper()
        if not ngay_ban_hanh and "Ngày ban hành" in row_text:
            ngay_ban_hanh = _normalize_date(row_text)
        if not ngay_hieu_luc and ("Ngày có hiệu lực" in row_text or "Ngày hiệu lực" in row_text):
            ngay_hieu_luc = _normalize_date(row_text)
        if not ten_van_ban and "Trích yếu" in row_text:
            cells = [_clean_whitespace_line(c.text_content()) for c in row.xpath("./th|./td")]
            if len(cells) >= 2 and len(cells[-1]) > 10:
                ten_van_ban = cells[-1]

    # Quét dòng dạng "Ban hành: 26/12/2024 - Hiệu lực: 01/01/2025" (congbao.chinhphu.vn)
    if not ngay_ban_hanh:
        m_bh = re.search(r"Ban\s+hành\s*:\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4})", raw_html, re.IGNORECASE)
        if m_bh:
            ngay_ban_hanh = _normalize_date(m_bh.group(1))
    if not ngay_hieu_luc:
        m_hl = re.search(r"Hiệu\s+lực\s*:\s*(\d{1,2}[/-]\d{1,2}[/-]\d{4})", raw_html, re.IGNORECASE)
        if m_hl:
            ngay_hieu_luc = _normalize_date(m_hl.group(1))

    # Tiêu đề chính
    if not ten_van_ban:
        for xp in ("//h1[contains(@class,'title')]", "//h1", "//title"):
            nodes = tree.xpath(xp)
            if nodes:
                cand = _clean_whitespace_line(nodes[0].text_content())
                cand = _BAN_HANH_PREFIX_RE.sub("", cand).strip()
                cand = re.split(r"\s*\|\s*", cand)[0].strip()
                if len(cand) > 8 and "trang chủ" not in cand.lower():
                    ten_van_ban = cand
                    break

    if not so_hieu:
        m = _SO_HIEU_RE.search(ten_van_ban)
        if m:
            so_hieu = m.group(1).upper()

    loai_van_ban = _infer_doc_type(so_hieu, ten_van_ban)
    return {
        "so_hieu": so_hieu,
        "ten_van_ban": ten_van_ban,
        "loai_van_ban": loai_van_ban,
        "ngay_ban_hanh": ngay_ban_hanh,
        "ngay_hieu_luc": ngay_hieu_luc,
    }


def _collect_attachment_urls(tree, raw_html: str, page_url: str) -> tuple[list[str], list[str]]:
    """Thu thập danh sách file đính kèm (.docx, .pdf) đã qua allowlist, giữ đúng thứ tự."""
    docx_urls: list[str] = []
    pdf_urls: list[str] = []
    seen: set[str] = set()

    def register(candidate: str) -> None:
        resolved = urljoin(page_url, candidate.strip())
        if resolved in seen:
            return
        try:
            validated = validate_official_legal_url(resolved)
        except ValueError:
            return
        parsed_v = urlparse(validated)
        low = parsed_v.path.lower()
        is_congbao_blob = (
            (parsed_v.hostname or "").lower() == "congbaocdn.chinhphu.vn"
            and "/congbaocp/vanban/" in low
        )
        if low.endswith(".docx"):
            seen.add(validated)
            docx_urls.append(validated)
        elif low.endswith(".pdf") or (
            is_congbao_blob and not low.endswith((".doc", ".zip", ".rar", ".xls", ".xlsx"))
        ):
            seen.add(validated)
            pdf_urls.append(validated)

    for href in tree.xpath("//a/@href"):
        register(href)
    for match in _CDN_FILE_URL_RE.findall(raw_html):
        register(match)

    return docx_urls, pdf_urls


def fetch_official_legal_url(url: str, max_bytes: int = 20 * 1024 * 1024) -> FetchedLegalDocument:
    """
    Tải và trích xuất toàn văn văn bản pháp luật từ cổng thông tin chính thống của Nhà nước.
    Hỗ trợ:
    - URL trỏ trực tiếp tới file .pdf / .docx / .txt / .md
    - Trang HTML toàn văn (div.toanvancontent, div#block_detail...) có giữ bảng Markdown
    - Trang metadata kèm file đính kèm chính thức (congbao.chinhphu.vn, chinhphu.vn, vanban.chinhphu.vn)
    """
    validated_url = validate_official_legal_url(url)

    with _create_http_client() as client:
        final_url, content_type, body = _safe_get_bytes(client, validated_url, max_bytes=max_bytes)
        path_ext = Path(unquote(urlparse(final_url).path)).suffix.lower()

        is_direct_file = (
            path_ext in _DIRECT_EXTS
            or "application/pdf" in content_type
            or "wordprocessingml" in content_type
            or content_type.startswith("text/plain")
        )
        if is_direct_file:
            filename = _safe_filename_from_url(final_url, fallback=f"legal_doc{path_ext or '.pdf'}")
            if Path(filename).suffix.lower() not in _DIRECT_EXTS:
                if "pdf" in content_type:
                    filename += ".pdf"
                elif "wordprocessingml" in content_type:
                    filename += ".docx"
                else:
                    filename += ".txt"
            text = extract_text_from_bytes(filename, body)
            so_hieu, ten_van_ban, loai_van_ban = _extract_metadata_from_text(text)
            return FetchedLegalDocument(
                filename=filename,
                text=text,
                source_url=final_url,
                so_hieu=so_hieu,
                ten_van_ban=ten_van_ban,
                loai_van_ban=loai_van_ban,
            )

        raw_html = body.decode("utf-8", errors="replace")
        tree = lxml_html.fromstring(raw_html)
        meta = _extract_metadata_from_html(tree, raw_html)

        # Ưu tiên 1: Trích xuất trực tiếp toàn văn từ HTML DOM
        best_html_text = ""
        for xp in _CONTENT_XPATHS:
            for node in tree.xpath(xp):
                extracted = _extract_html_element_text(node)
                if (
                    len(extracted) >= 600
                    and _ARTICLE_HEADING_RE.search(extracted)
                    and len(extracted) > len(best_html_text)
                ):
                    best_html_text = extracted

        if best_html_text:
            if not meta["so_hieu"] or not meta["ten_van_ban"]:
                inferred_so, inferred_ten, inferred_loai = _extract_metadata_from_text(best_html_text)
                meta["so_hieu"] = meta["so_hieu"] or inferred_so
                meta["ten_van_ban"] = meta["ten_van_ban"] or inferred_ten
                meta["loai_van_ban"] = meta["loai_van_ban"] or inferred_loai
            slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", meta["so_hieu"] or "vbpl_document").strip("_").lower()
            return FetchedLegalDocument(
                filename=f"{slug}.html.txt",
                text=best_html_text,
                source_url=final_url,
                so_hieu=meta["so_hieu"],
                ten_van_ban=meta["ten_van_ban"],
                loai_van_ban=meta["loai_van_ban"],
                ngay_ban_hanh=meta["ngay_ban_hanh"],
                ngay_hieu_luc=meta["ngay_hieu_luc"],
            )

        # Ưu tiên 2: Tải và ghép nối tệp đính kèm chính thức (.docx / .pdf)
        docx_urls, pdf_urls = _collect_attachment_urls(tree, raw_html, final_url)
        last_error: Exception | None = None
        for group in (docx_urls, pdf_urls):
            if not group:
                continue
            parts: list[str] = []
            first_name = ""
            group_failed = False
            for file_url in group:
                try:
                    f_final, f_ct, f_bytes = _safe_get_bytes(client, file_url, max_bytes=max_bytes)
                    fname = _safe_filename_from_url(f_final, fallback="attachment.pdf")
                    if f_bytes.startswith(b"%PDF") and not fname.lower().endswith(".pdf"):
                        fname += ".pdf"
                    elif "wordprocessingml" in f_ct and not fname.lower().endswith(".docx"):
                        fname += ".docx"
                    extracted = extract_text_from_bytes(fname, f_bytes)
                    if not first_name:
                        first_name = fname
                    parts.append(extracted.strip())
                except Exception as exc:
                    last_error = exc
                    group_failed = True
                    break
            if not group_failed and parts:
                combined = "\n\n".join(p for p in parts if p)
                if not meta["so_hieu"] or not meta["ten_van_ban"]:
                    inferred_so, inferred_ten, inferred_loai = _extract_metadata_from_text(combined)
                    meta["so_hieu"] = meta["so_hieu"] or inferred_so
                    meta["ten_van_ban"] = meta["ten_van_ban"] or inferred_ten
                    meta["loai_van_ban"] = meta["loai_van_ban"] or inferred_loai
                return FetchedLegalDocument(
                    filename=first_name or "official_attachment.pdf",
                    text=combined,
                    source_url=final_url,
                    so_hieu=meta["so_hieu"],
                    ten_van_ban=meta["ten_van_ban"],
                    loai_van_ban=meta["loai_van_ban"],
                    ngay_ban_hanh=meta["ngay_ban_hanh"],
                    ngay_hieu_luc=meta["ngay_hieu_luc"],
                )

        if last_error is not None:
            raise ValueError(
                f"Không thể trích xuất toàn văn từ tệp đính kèm trên trang ({last_error}). "
                "Vui lòng ưu tiên dán link Công báo Chính phủ (congbao.chinhphu.vn) có bản PDF điện tử "
                "hoặc tải file .docx/.pdf text-based lên trực tiếp."
            ) from last_error

        raise ValueError(
            "Không tìm thấy toàn văn HTML hoặc tệp đính kèm .docx/.pdf trích xuất được từ URL này "
            "(có thể trang sử dụng render phía trình duyệt như vbpl.vn mới). "
            "Vui lòng dùng URL từ congbao.chinhphu.vn / chinhphu.vn hoặc tải file lên trực tiếp."
        )
