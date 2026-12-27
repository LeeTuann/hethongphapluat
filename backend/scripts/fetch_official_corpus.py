"""
Tải bộ văn bản pháp luật Giao thông đường bộ toàn văn chính thống
từ Cổng Thông tin điện tử Chính phủ & Công báo nước CHXHCN Việt Nam.

Chạy từ thư mục gốc dự án:
    backend\\.venv\\Scripts\\python.exe backend\\scripts\\fetch_official_corpus.py
"""

from __future__ import annotations

import hashlib
import io
import json
import sys
from pathlib import Path

import httpx
from pypdf import PdfReader

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.parser import extract_text_from_bytes  # noqa: E402
from app.rag.url_importer import validate_official_legal_url  # noqa: E402

CORPUS_DIR = PROJECT_ROOT / "data" / "raw" / "corpus"

# Sắp xếp để 168/2024/NĐ-CP được nạp trước 100/2019/NĐ-CP -> khóa ngoại 3NF replaced_by_doc_id tự liên kết.
CORPUS_SPECS: list[dict] = [
    {
        "filename": "luat_36_2024_qh15.txt",
        "so_hieu": "36/2024/QH15",
        "ten_van_ban": "Luật Trật tự, an toàn giao thông đường bộ",
        "loai_van_ban": "Luật",
        "linh_vuc": "tai_nguyen_giao_thong",
        "ngay_ban_hanh": "2024-06-27",
        "ngay_hieu_luc": "2025-01-01",
        "trang_thai": "con_hieu_luc",
        "van_ban_thay_the": "",
        "source_url": "https://chinhphu.vn/?pageid=27160&docid=211194&classid=1&orggroupid=1",
        "pdf_urls": [
            "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/9/36-2024-qh15.pdf",
            "https://datafiles.chinhphu.vn/cpp/files/vbpq/2024/9/36-2024-qh15_tiep.pdf",
        ],
    },
    {
        "filename": "nd_168_2024_nd_cp.txt",
        "so_hieu": "168/2024/NĐ-CP",
        "ten_van_ban": "Nghị định quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông trong lĩnh vực giao thông đường bộ; trừ điểm, phục hồi điểm giấy phép lái xe",
        "loai_van_ban": "Nghị định",
        "linh_vuc": "tai_nguyen_giao_thong",
        "ngay_ban_hanh": "2024-12-26",
        "ngay_hieu_luc": "2025-01-01",
        "trang_thai": "con_hieu_luc",
        "van_ban_thay_the": "",
        "source_url": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-168-2024-nd-cp-43733.htm",
        "pdf_urls": [
            "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/12/43733/54010-1-202575-76168-2024-nd-cp.pdf",
            "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/12/43733/54013-1-202577-78168-2024-nd-cp.pdf",
        ],
    },
    {
        "filename": "nd_238_2026_nd_cp.txt",
        "so_hieu": "238/2026/NĐ-CP",
        "ten_van_ban": "Nghị định sửa đổi, bổ sung một số điều của Nghị định số 168/2024/NĐ-CP về xử phạt vi phạm hành chính về trật tự, an toàn giao thông trong lĩnh vực giao thông đường bộ; trừ điểm, phục hồi điểm giấy phép lái xe",
        "loai_van_ban": "Nghị định",
        "linh_vuc": "tai_nguyen_giao_thong",
        "ngay_ban_hanh": "2026-06-26",
        "ngay_hieu_luc": "2026-08-15",
        "trang_thai": "con_hieu_luc",
        "van_ban_thay_the": "",
        "source_url": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-238-2026-nd-cp-469913.htm",
        "pdf_urls": [
            "https://congbaocdn.chinhphu.vn/180507251028987904/2026/7/13/469913-1783914973_v1_1783915444_signed.pdf",
        ],
    },
    {
        "filename": "nd_151_2024_nd_cp.txt",
        "so_hieu": "151/2024/NĐ-CP",
        "ten_van_ban": "Nghị định quy định chi tiết một số điều và biện pháp thi hành Luật Trật tự, an toàn giao thông đường bộ",
        "loai_van_ban": "Nghị định",
        "linh_vuc": "tai_nguyen_giao_thong",
        "ngay_ban_hanh": "2024-11-15",
        "ngay_hieu_luc": "2025-01-01",
        "trang_thai": "con_hieu_luc",
        "van_ban_thay_the": "",
        "source_url": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-151-2024-nd-cp-43411.htm",
        "pdf_urls": [
            "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2024/11/43411/53258-1-20241379-1380151-2024-nd-cp.pdf",
        ],
    },
    {
        "filename": "nd_100_2019_nd_cp.txt",
        "so_hieu": "100/2019/NĐ-CP",
        "ten_van_ban": "Nghị định quy định xử phạt vi phạm hành chính trong lĩnh vực giao thông đường bộ và đường sắt",
        "loai_van_ban": "Nghị định",
        "linh_vuc": "tai_nguyen_giao_thong",
        "ngay_ban_hanh": "2019-12-30",
        "ngay_hieu_luc": "2020-01-01",
        "trang_thai": "het_hieu_luc",
        "van_ban_thay_the": "168/2024/NĐ-CP",
        "source_url": "https://congbao.chinhphu.vn/van-ban/nghi-dinh-so-100-2019-nd-cp-30341.htm",
        "pdf_urls": [
            "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2019/12/30341/29262-1-202021-22100-2019-nd-cp.pdf",
            "https://congbaocdn.chinhphu.vn/CongBaoCP/VanBan/2019/12/30341/29265-1-202023-24100-2019-nd-cp.pdf",
        ],
    },
]


def main() -> None:
    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[dict] = []

    with httpx.Client(
        timeout=httpx.Timeout(60.0, connect=15.0),
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; VNLegalHybridRAG/1.0)"},
    ) as client:
        for spec in CORPUS_SPECS:
            validate_official_legal_url(spec["source_url"])
            parts: list[str] = []
            total_pages = 0

            for pdf_url in spec["pdf_urls"]:
                validate_official_legal_url(pdf_url)
                print(f"[GET] {spec['so_hieu']} <- {pdf_url}")
                resp = client.get(pdf_url)
                resp.raise_for_status()
                pdf_bytes = resp.content
                reader = PdfReader(io.BytesIO(pdf_bytes))
                total_pages += len(reader.pages)
                extracted = extract_text_from_bytes(Path(pdf_url).name, pdf_bytes)
                parts.append(extracted.strip())

            full_text = "\n\n".join(p for p in parts if p).strip() + "\n"
            out_path = CORPUS_DIR / spec["filename"]
            out_path.write_text(full_text, encoding="utf-8")
            sha256 = hashlib.sha256(full_text.encode("utf-8")).hexdigest()

            entry = {
                "filename": spec["filename"],
                "so_hieu": spec["so_hieu"],
                "ten_van_ban": spec["ten_van_ban"],
                "loai_van_ban": spec["loai_van_ban"],
                "linh_vuc": spec["linh_vuc"],
                "ngay_ban_hanh": spec["ngay_ban_hanh"],
                "ngay_hieu_luc": spec["ngay_hieu_luc"],
                "trang_thai": spec["trang_thai"],
                "van_ban_thay_the": spec["van_ban_thay_the"],
                "source_url": spec["source_url"],
                "pdf_urls": spec["pdf_urls"],
                "pdf_pages": total_pages,
                "char_count": len(full_text),
                "sha256": sha256,
            }
            manifest.append(entry)
            print(
                f"[OK]  {spec['so_hieu']} -> {out_path.name} "
                f"({total_pages} trang, {len(full_text):,} ký tự)"
            )

    manifest_path = CORPUS_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[DONE] Đã lưu manifest tại {manifest_path}")


if __name__ == "__main__":
    main()
