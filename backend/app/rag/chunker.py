import re

from app.schemas import ChunkItem, DocumentCreateMeta

CHUONG_RE = re.compile(r"^\s*(Chương\s+[IVXLCDM\d]+[^\n]*)", re.IGNORECASE)
DIEU_RE = re.compile(r"^\s*(Điều\s+\d+\.?\s*[^\n]*)", re.IGNORECASE)
KHOAN_RE = re.compile(r"^\s*(\d+)\.\s+(.+)")


def _make_chunk_id(doc_id: str, strategy: str, idx: int) -> str:
    return f"{doc_id}_{strategy}_{idx:04d}"


def fixed_size_chunk(
    text: str,
    doc_id: str,
    meta: DocumentCreateMeta,
    chunk_size: int = 500,
    overlap: int = 80,
) -> list[ChunkItem]:
    """Baseline Naive RAG: cắt đoạn cố định theo ký tự, không bám cấu trúc Điều/Khoản."""
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []

    chunks: list[ChunkItem] = []
    start = 0
    idx = 0
    step = max(chunk_size - overlap, 100)

    while start < len(clean):
        end = min(start + chunk_size, len(clean))
        segment = clean[start:end].strip()
        if segment:
            chunks.append(
                ChunkItem(
                    chunk_id=_make_chunk_id(doc_id, "fixed", idx),
                    doc_id=doc_id,
                    strategy="fixed",
                    so_hieu=meta.so_hieu,
                    ten_van_ban=meta.ten_van_ban,
                    chuong="",
                    dieu="",
                    khoan="",
                    trang_thai=meta.trang_thai,
                    source_url=meta.source_url,
                    is_table="|" in segment and "---" in segment,
                    chunk_index=idx,
                    content=segment,
                )
            )
            idx += 1
        if end >= len(clean):
            break
        start += step

    return chunks


def _build_header(meta: DocumentCreateMeta, chuong: str, dieu_label: str) -> str:
    parts = [meta.so_hieu]
    if chuong:
        parts.append(chuong)
    if dieu_label:
        parts.append(dieu_label)
    return "[" + " | ".join(parts) + "]"


def _extract_dieu_short(dieu_heading: str) -> str:
    match = re.match(r"^(Điều\s+\d+)", dieu_heading.strip(), re.IGNORECASE)
    return match.group(1) if match else dieu_heading.strip()[:40]


def legal_structure_chunk(
    text: str,
    doc_id: str,
    meta: DocumentCreateMeta,
    max_chars: int = 1200,
) -> list[ChunkItem]:
    """
    Structure-aware Chunking cho văn bản pháp luật Việt Nam:
    - Tách theo ranh giới Chương -> Điều -> Khoản.
    - Bảo toàn bảng biểu Markdown (is_table=True).
    - Gắn header ngữ cảnh cha ([Số hiệu | Chương | Điều]) vào đầu mỗi chunk.
    """
    lines = [line.rstrip() for line in (text or "").splitlines()]
    chunks: list[ChunkItem] = []

    current_chuong = ""
    expecting_chuong_title = False
    current_dieu_heading = ""
    current_dieu_short = ""
    dieu_lines: list[str] = []
    idx = 0

    def flush_dieu() -> None:
        nonlocal idx, dieu_lines
        body = "\n".join(dieu_lines).strip()
        dieu_lines = []
        if not body and not current_dieu_heading:
            return

        # Bỏ qua dòng ghi chú meta đầu file nếu chưa tới Điều 1
        if not current_dieu_heading and (body.startswith("[GHI CHÚ") or len(body) < 40):
            return

        header = _build_header(meta, current_chuong, current_dieu_heading or "Phần mở đầu")
        full_text = f"{header}\n{body}".strip() if body else header

        # Nếu cả Điều đủ gọn hoặc có bảng biểu ngắn, giữ nguyên 1 chunk để LLM thấy trọn ngữ cảnh
        has_table = bool(re.search(r"^\|.+\|\s*$\n^\|[\s\-:|]+\|\s*$", body, re.MULTILINE))
        if len(full_text) <= max_chars:
            chunks.append(
                ChunkItem(
                    chunk_id=_make_chunk_id(doc_id, "structure", idx),
                    doc_id=doc_id,
                    strategy="structure",
                    so_hieu=meta.so_hieu,
                    ten_van_ban=meta.ten_van_ban,
                    chuong=current_chuong,
                    dieu=current_dieu_short,
                    khoan="",
                    trang_thai=meta.trang_thai,
                    source_url=meta.source_url,
                    is_table=has_table,
                    chunk_index=idx,
                    content=full_text,
                )
            )
            idx += 1
            return

        # Nếu Điều dài, tách theo từng Khoản (1., 2., ...) và giữ nguyên bảng Markdown thành chunk riêng
        sub_blocks: list[tuple[str, bool, str]] = []  # (text, is_table, khoan_label)
        cur_lines: list[str] = []
        cur_khoan = ""
        cur_is_table = False

        for line in body.splitlines():
            stripped = line.strip()
            if not stripped:
                if cur_lines and cur_is_table:
                    sub_blocks.append(("\n".join(cur_lines).strip(), True, cur_khoan))
                    cur_lines = []
                    cur_is_table = False
                continue

            is_table_line = stripped.startswith("|") and stripped.endswith("|")
            if is_table_line:
                if cur_lines and not cur_is_table:
                    sub_blocks.append(("\n".join(cur_lines).strip(), False, cur_khoan))
                    cur_lines = []
                cur_is_table = True
                cur_lines.append(stripped)
                continue

            if cur_is_table and cur_lines:
                sub_blocks.append(("\n".join(cur_lines).strip(), True, cur_khoan))
                cur_lines = []
                cur_is_table = False

            km = KHOAN_RE.match(stripped)
            if km:
                if cur_lines:
                    sub_blocks.append(("\n".join(cur_lines).strip(), False, cur_khoan))
                    cur_lines = []
                cur_khoan = f"Khoản {km.group(1)}"
            cur_lines.append(stripped)

        if cur_lines:
            sub_blocks.append(("\n".join(cur_lines).strip(), cur_is_table, cur_khoan))

        for block_text, is_tbl, khoan_label in sub_blocks:
            if not block_text:
                continue
            block_header = _build_header(
                meta,
                current_chuong,
                f"{current_dieu_heading} - {khoan_label}".strip(" -") if khoan_label else current_dieu_heading,
            )
            chunks.append(
                ChunkItem(
                    chunk_id=_make_chunk_id(doc_id, "structure", idx),
                    doc_id=doc_id,
                    strategy="structure",
                    so_hieu=meta.so_hieu,
                    ten_van_ban=meta.ten_van_ban,
                    chuong=current_chuong,
                    dieu=current_dieu_short,
                    khoan=khoan_label,
                    trang_thai=meta.trang_thai,
                    source_url=meta.source_url,
                    is_table=is_tbl,
                    chunk_index=idx,
                    content=f"{block_header}\n{block_text}",
                )
            )
            idx += 1

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            if dieu_lines:
                dieu_lines.append("")
            continue

        chuong_match = CHUONG_RE.match(line)
        if chuong_match:
            flush_dieu()
            current_chuong = chuong_match.group(1).strip()
            expecting_chuong_title = True
            current_dieu_heading = ""
            current_dieu_short = ""
            continue

        dieu_match = DIEU_RE.match(line)
        if dieu_match:
            expecting_chuong_title = False
            flush_dieu()
            current_dieu_heading = dieu_match.group(1).strip()
            current_dieu_short = _extract_dieu_short(current_dieu_heading)
            continue

        if expecting_chuong_title and not current_dieu_heading and line == line.upper():
            current_chuong = f"{current_chuong} - {line}"
            expecting_chuong_title = False
            continue

        expecting_chuong_title = False
        dieu_lines.append(line)

    flush_dieu()

    # Fallback nếu tài liệu không có cấu trúc Điều/Khoản chuẩn
    if not chunks and (text or "").strip():
        return [
            ChunkItem(
                chunk_id=_make_chunk_id(doc_id, "structure", i),
                doc_id=doc_id,
                strategy="structure",
                so_hieu=meta.so_hieu,
                ten_van_ban=meta.ten_van_ban,
                chuong="",
                dieu="",
                khoan="",
                trang_thai=meta.trang_thai,
                source_url=meta.source_url,
                is_table=c.is_table,
                chunk_index=i,
                content=f"[{meta.so_hieu}]\n{c.content}",
            )
            for i, c in enumerate(fixed_size_chunk(text, doc_id, meta, chunk_size=max_chars, overlap=120))
        ]

    return chunks
