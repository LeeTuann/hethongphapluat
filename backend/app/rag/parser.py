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


_MD_SEP_RE = re.compile(r"^\|\s*:?-{2,}:?(?:\s*\|\s*:?-{2,}:?)*\s*\|$")


def _rows_to_markdown(rows: list[list[str]]) -> str:
    cleaned_rows: list[list[str]] = []
    for raw in rows:
        cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in raw]
        if any(cells):
            cleaned_rows.append(cells)
    if not cleaned_rows:
        return ""
    col_count = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_count - len(r)) for r in cleaned_rows]
    header = "| " + " | ".join(padded[0]) + " |"
    separator = "| " + " | ".join("---" for _ in range(col_count)) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, separator, *body])


def _table_to_markdown(table) -> str:
    rows = [[cell.text for cell in row.cells] for row in table.rows]
    return _rows_to_markdown(rows)


def _is_pipe_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 2


def _pipe_cols(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _norm_header_row(line: str) -> tuple[str, ...]:
    return tuple(re.sub(r"\s+", " ", c).lower() for c in _pipe_cols(line))


def _merge_multipage_markdown_tables(text: str) -> str:
    """
    Ghép các đoạn bảng Markdown bị ngắt qua trang (DOCX/PDF):
    - Nếu bảng sau lặp lại dòng header giống hệt bảng trước (cùng số cột), bỏ header lặp và nối dòng dữ liệu.
    - Nếu khối sau chỉ gồm các dòng `| ... |` cùng số cột (không có dòng `| --- |`), nối thẳng vào bảng trước.
    """
    if "|" not in text:
        return text

    blocks = re.split(r"\n\s*\n", text.strip())
    merged: list[str] = []

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue

        cur_all_pipes = all(_is_pipe_row(ln) for ln in lines)
        if merged and cur_all_pipes:
            prev_lines = [ln.strip() for ln in merged[-1].splitlines() if ln.strip()]
            prev_is_table = (
                len(prev_lines) >= 2
                and _is_pipe_row(prev_lines[0])
                and bool(_MD_SEP_RE.match(prev_lines[1]))
            )
            if prev_is_table:
                prev_col_count = len(_pipe_cols(prev_lines[0]))
                prev_header = _norm_header_row(prev_lines[0])

                # Trường hợp 1: bảng trang sau có lặp header + separator
                if (
                    len(lines) >= 3
                    and bool(_MD_SEP_RE.match(lines[1]))
                    and len(_pipe_cols(lines[0])) == prev_col_count
                    and _norm_header_row(lines[0]) == prev_header
                ):
                    merged[-1] = "\n".join([*prev_lines, *lines[2:]])
                    continue

                # Trường hợp 2: bảng trang sau chỉ gồm các dòng dữ liệu nối tiếp
                if (
                    not _MD_SEP_RE.match(lines[0])
                    and all(not _MD_SEP_RE.match(ln) for ln in lines)
                    and all(len(_pipe_cols(ln)) == prev_col_count for ln in lines)
                ):
                    merged[-1] = "\n".join([*prev_lines, *lines])
                    continue

        merged.append(block.strip())

    return "\n\n".join(merged)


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

    return _merge_multipage_markdown_tables("\n\n".join(parts))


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

    # Tùy chọn nâng cao: nếu môi trường có cài pdfplumber, bổ sung bảng biểu Markdown
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(io.BytesIO(data)) as pdf:
            enhanced_pages: list[str] = []
            for idx, page_text in enumerate(cleaned):
                additions: list[str] = []
                if idx < len(pdf.pages) and "|" not in page_text:
                    for table in pdf.pages[idx].extract_tables() or []:
                        if table and len(table) >= 2 and max(len(r or []) for r in table) >= 2:
                            md_tbl = _rows_to_markdown(
                                [[c or "" for c in (r or [])] for r in table]
                            )
                            if md_tbl:
                                additions.append(md_tbl)
                if additions:
                    enhanced_pages.append(page_text + "\n\n" + "\n\n".join(additions))
                else:
                    enhanced_pages.append(page_text)
            cleaned = enhanced_pages
    except Exception:
        pass

    return _merge_multipage_markdown_tables("\n\n".join(cleaned))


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
