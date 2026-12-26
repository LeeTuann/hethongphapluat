import io
import re
from collections import Counter
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader

_PAGE_NUMBER_RE = re.compile(
    r"^\s*(?:trang\s+\d+(?:\s*/\s*\d+)?|[-–—]?\s*\d+\s*[-–—]?|\d+\s*/\s*\d+)\s*$",
    re.IGNORECASE,
)
_CONG_BAO_HEADER_RE = re.compile(
    r"^\s*(?:\d+\s+)?CÔNG\s+BÁO\s*/\s*Số\s+[^\n]+$",
    re.IGNORECASE,
)


def _table_to_markdown(table) -> str:
    rows: list[list[str]] = []
    for row in table.rows:
        cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    header = "| " + " | ".join(rows[0]) + " |"
    separator = "| " + " | ".join("---" for _ in rows[0]) + " |"
    body = ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join([header, separator, *body])


def _extract_docx(data: bytes) -> str:
    """Trích xuất văn bản DOCX theo đúng thứ tự đoạn văn và bảng biểu sang Markdown."""
    doc = DocxDocument(io.BytesIO(data))
    parts: list[str] = []

    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            text = Paragraph(child, doc).text.strip()
            if text:
                parts.append(text)
        elif isinstance(child, CT_Tbl):
            md_table = _table_to_markdown(Table(child, doc))
            if md_table:
                parts.append(md_table)

    return "\n\n".join(parts)


def _clean_pdf_pages(raw_pages: list[str]) -> list[str]:
    """Loại bỏ số trang lẻ và các dòng header/footer ngắn lặp lại ở >= 3 trang."""
    line_page_counts: Counter[str] = Counter()
    split_pages: list[list[str]] = []
    for page in raw_pages:
        lines = [line.strip() for line in page.splitlines() if line.strip()]
        split_pages.append(lines)
        for unique_line in set(lines):
            if 3 <= len(unique_line) <= 90:
                line_page_counts[unique_line] += 1

    repeating_headers = (
        {line for line, cnt in line_page_counts.items() if cnt >= 3}
        if len(raw_pages) >= 3
        else set()
    )

    cleaned_pages: list[str] = []
    for lines in split_pages:
        kept = [
            line
            for line in lines
            if not _PAGE_NUMBER_RE.match(line)
            and not _CONG_BAO_HEADER_RE.match(line)
            and line not in repeating_headers
        ]
        if kept:
            cleaned_pages.append("\n".join(kept))
    return cleaned_pages


def _extract_pdf(data: bytes) -> str:
    """Trích xuất nội dung từ PDF text-based (từ chối PDF scan ảnh không có chữ theo E-legal-rag-003)."""
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise ValueError(
            "[E-legal-rag-003] File PDF bị hỏng hoặc không đúng định dạng."
        ) from exc

    raw_pages: list[str] = []
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        if text:
            raw_pages.append(text)

    total_chars = sum(len(re.sub(r"\s+", "", p)) for p in raw_pages)
    if not raw_pages or total_chars < 20:
        raise ValueError(
            "[E-legal-rag-003] Không thể trích xuất nội dung văn bản (file PDF rỗng hoặc là bản scan ảnh, hệ thống chưa hỗ trợ OCR)."
        )

    cleaned = _clean_pdf_pages(raw_pages)
    return "\n\n".join(cleaned)


def extract_text_from_bytes(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in {".txt", ".md"}:
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return data.decode("utf-8-sig", errors="replace")
    if ext == ".docx":
        return _extract_docx(data)
    if ext == ".pdf":
        return _extract_pdf(data)
    raise ValueError(
        f"[E-legal-rag-003] Định dạng file '{ext}' chưa được hỗ trợ. Vui lòng dùng .txt, .md, .docx hoặc .pdf."
    )
