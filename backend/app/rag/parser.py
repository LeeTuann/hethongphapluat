import io
from pathlib import Path

from docx import Document as DocxDocument
from pypdf import PdfReader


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


def _extract_pdf(data: bytes) -> str:
    """Trích xuất nội dung từ PDF text-based (không OCR PDF scan ảnh)."""
    reader = PdfReader(io.BytesIO(data))
    pages: list[str] = []
    for idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(text)
        else:
            pages.append(f"[Trang {idx}: không trích xuất được văn bản - có thể là PDF scan]")
    return "\n\n".join(pages)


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
        f"Định dạng file '{ext}' chưa được hỗ trợ. Vui lòng dùng .txt, .md, .docx hoặc .pdf."
    )
