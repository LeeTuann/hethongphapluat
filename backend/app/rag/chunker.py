import re

from app.rag.domains import normalize_domain_id
from app.schemas import ChunkItem, DocumentCreateMeta

CHUONG_RE = re.compile(
    r"^\s*(Chương\s+[IVXLCDM\d]+(?:\s*$|\s*[.:–—-]\s*\S[^\n]*))",
    re.IGNORECASE,
)
MUC_RE = re.compile(
    r"^\s*(Mục\s+[IVXLCDM\d]+(?:\s*$|\s*[.:–—-]\s*\S[^\n]*))",
    re.IGNORECASE,
)
DIEU_RE = re.compile(
    r"^\s*(Điều\s+\d+[a-zA-ZđĐ]?(?:\s*[.:]\s*\S|\s+[–—-]\s+\S)[^\n]*)",
    re.IGNORECASE,
)
KHOAN_RE = re.compile(r"^\s*(\d+)\.\s+(.+)")
DIEM_RE = re.compile(r"^\s*([a-zđ])\)\s+(.+)", re.IGNORECASE)

_SUPPLEMENTARY_KEYWORDS: tuple[str, ...] = (
    "trừ điểm",
    "tước quyền sử dụng",
    "hình thức xử phạt bổ sung",
    "biện pháp khắc phục hậu quả",
)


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
                    linh_vuc=normalize_domain_id(meta.linh_vuc),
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


def _build_header(meta: DocumentCreateMeta, section_ctx: str, dieu_label: str) -> str:
    parts = [meta.so_hieu]
    if section_ctx:
        parts.append(section_ctx)
    if dieu_label:
        parts.append(dieu_label)
    return "[" + " | ".join(parts) + "]"


def _extract_dieu_short(dieu_heading: str) -> str:
    match = re.match(r"^(Điều\s+\d+[a-zA-ZđĐ]?)", dieu_heading.strip(), re.IGNORECASE)
    return match.group(1) if match else dieu_heading.strip()[:40]


def _extract_khoan_num(khoan_label: str) -> str:
    m = re.search(r"(\d+)", khoan_label)
    return m.group(1) if m else ""


def _find_supplementary_notes(
    sub_blocks: list[tuple[str, bool, str]]
) -> dict[str, list[str]]:
    """
    Đặc thù luật xử phạt VN (như NĐ 168/2024):
    Mức phạt tiền ở Khoản 1..N, nhưng quy định trừ điểm/tước GPLX thường nằm ở các Khoản cuối Điều
    và tham chiếu ngược kiểu 'hành vi quy định tại khoản 1, khoản 3 Điều này bị trừ 04 điểm'.
    Trả về map: khoan_num -> danh sách dòng quy định bổ sung liên quan.
    """
    notes_by_khoan: dict[str, list[str]] = {}

    for block_text, is_tbl, khoan_label in sub_blocks:
        if is_tbl or not khoan_label:
            continue
        k_num = _extract_khoan_num(khoan_label)
        lower_block = block_text.lower()
        if not any(kw in lower_block for kw in _SUPPLEMENTARY_KEYWORDS):
            continue

        # Quét từng dòng/điểm trong khoản xử phạt bổ sung để map chính xác về khoản bị tham chiếu
        for line in block_text.splitlines():
            clean_line = line.strip()
            if not clean_line:
                continue
            low_line = clean_line.lower()
            # Nếu là tiêu đề khoản xử phạt bổ sung, lưu lại cho các tham chiếu trong cả block
            refs = re.findall(r"\bkhoản\s+(\d+)\b", low_line)
            if not refs:
                continue
            for ref in set(refs):
                if ref == k_num:
                    continue
                snippet = f"({khoan_label}) {clean_line}"
                bucket = notes_by_khoan.setdefault(ref, [])
                if snippet not in bucket:
                    bucket.append(snippet)

    return notes_by_khoan


def _split_long_khoan_by_diem(block_text: str, max_chars: int) -> list[str]:
    """Parent-Child ở cấp Khoản -> Điểm (a, b, c, đ...) khi 1 Khoản quá dài, vẫn giữ câu dẫn đầu Khoản."""
    if len(block_text) <= max_chars:
        return [block_text]

    lines = block_text.splitlines()
    preamble: list[str] = []
    diem_groups: list[list[str]] = []
    cur: list[str] = []

    for line in lines:
        if DIEM_RE.match(line):
            if cur:
                diem_groups.append(cur)
                cur = []
            cur.append(line)
        else:
            if not diem_groups:
                preamble.append(line)
            else:
                cur.append(line)
    if cur:
        diem_groups.append(cur)

    if not diem_groups:
        return [block_text]

    lead = "\n".join(preamble).strip()
    pieces: list[str] = []
    buffer_items: list[str] = []

    for grp in diem_groups:
        grp_text = "\n".join(grp).strip()
        candidate = (lead + "\n" if lead else "") + "\n".join([*buffer_items, grp_text])
        if buffer_items and len(candidate) > max_chars:
            pieces.append((lead + "\n" if lead else "") + "\n".join(buffer_items))
            buffer_items = [grp_text]
        else:
            buffer_items.append(grp_text)

    if buffer_items:
        pieces.append((lead + "\n" if lead else "") + "\n".join(buffer_items))

    return pieces


def legal_structure_chunk(
    text: str,
    doc_id: str,
    meta: DocumentCreateMeta,
    max_chars: int = 1200,
) -> list[ChunkItem]:
    """
    Structure-aware Chunking cho văn bản pháp luật Việt Nam:
    - Tách theo ranh giới Chương -> Mục -> Điều -> Khoản -> Điểm.
    - Bảo toàn bảng biểu Markdown (is_table=True).
    - Gắn header ngữ cảnh cha ([Số hiệu | Chương | Mục | Điều]) vào đầu mỗi chunk.
    - Tự động đính kèm các khoản xử phạt bổ sung / trừ điểm GPLX cuối Điều có tham chiếu tới Khoản đó.
    """
    lines = [line.rstrip() for line in (text or "").splitlines()]
    chunks: list[ChunkItem] = []

    current_chuong = ""
    current_muc = ""
    expecting_chuong_title = False
    expecting_muc_title = False
    current_dieu_heading = ""
    current_dieu_short = ""
    dieu_lines: list[str] = []
    idx = 0

    def section_context() -> str:
        return " | ".join(p for p in (current_chuong, current_muc) if p)

    def flush_dieu() -> None:
        nonlocal idx, dieu_lines
        body = "\n".join(dieu_lines).strip()
        dieu_lines = []
        if not body and not current_dieu_heading:
            return

        # Bỏ qua dòng ghi chú meta đầu file nếu chưa tới Điều 1
        if not current_dieu_heading and (body.startswith("[GHI CHÚ") or len(body) < 40):
            return

        ctx = section_context()
        header = _build_header(meta, ctx, current_dieu_heading or "Phần mở đầu")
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
                    linh_vuc=normalize_domain_id(meta.linh_vuc),
                    chuong=ctx,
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

        # Tìm các quy định xử phạt bổ sung / trừ điểm GPLX cuối Điều có tham chiếu ngược tới từng Khoản
        supp_map = _find_supplementary_notes(sub_blocks)

        for block_text, is_tbl, khoan_label in sub_blocks:
            if not block_text:
                continue

            k_num = _extract_khoan_num(khoan_label)
            supp_notes = supp_map.get(k_num, []) if not is_tbl else []
            supp_suffix = (
                "\n[Quy định bổ sung / trừ điểm liên quan trong cùng Điều]:\n- "
                + "\n- ".join(supp_notes[:5])
                if supp_notes
                else ""
            )

            pieces = (
                [block_text]
                if is_tbl
                else _split_long_khoan_by_diem(block_text, max_chars=max_chars)
            )
            for piece in pieces:
                block_header = _build_header(
                    meta,
                    ctx,
                    f"{current_dieu_heading} - {khoan_label}".strip(" -")
                    if khoan_label
                    else current_dieu_heading,
                )
                chunks.append(
                    ChunkItem(
                        chunk_id=_make_chunk_id(doc_id, "structure", idx),
                        doc_id=doc_id,
                        strategy="structure",
                        so_hieu=meta.so_hieu,
                        ten_van_ban=meta.ten_van_ban,
                        linh_vuc=normalize_domain_id(meta.linh_vuc),
                        chuong=ctx,
                        dieu=current_dieu_short,
                        khoan=khoan_label,
                        trang_thai=meta.trang_thai,
                        source_url=meta.source_url,
                        is_table=is_tbl,
                        chunk_index=idx,
                        content=f"{block_header}\n{piece}{supp_suffix}",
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
            current_muc = ""
            expecting_chuong_title = True
            expecting_muc_title = False
            current_dieu_heading = ""
            current_dieu_short = ""
            continue

        muc_match = MUC_RE.match(line)
        if muc_match:
            flush_dieu()
            current_muc = muc_match.group(1).strip()
            expecting_chuong_title = False
            expecting_muc_title = True
            current_dieu_heading = ""
            current_dieu_short = ""
            continue

        dieu_match = DIEU_RE.match(line)
        if dieu_match:
            expecting_chuong_title = False
            expecting_muc_title = False
            flush_dieu()
            current_dieu_heading = dieu_match.group(1).strip()
            current_dieu_short = _extract_dieu_short(current_dieu_heading)
            continue

        is_upper_heading = line == line.upper() and any(ch.isalpha() for ch in line)
        if expecting_chuong_title and not current_dieu_heading and is_upper_heading:
            sep = " " if " - " in current_chuong else " - "
            current_chuong = f"{current_chuong}{sep}{line}"
            continue

        if expecting_muc_title and not current_dieu_heading and is_upper_heading:
            sep = " " if " - " in current_muc else " - "
            current_muc = f"{current_muc}{sep}{line}"
            continue

        expecting_chuong_title = False
        expecting_muc_title = False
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
                linh_vuc=normalize_domain_id(meta.linh_vuc),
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
