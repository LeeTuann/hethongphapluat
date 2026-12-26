import secrets
import sqlite3

import httpx
from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, UploadFile

from app.schemas import (
    ChunkItem,
    DocumentCreateMeta,
    DocumentImportUrlRequest,
    DocumentInfo,
    DocumentStatusUpdate,
    TrangThaiHieuLuc,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


def verify_admin_key(
    request: Request,
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> None:
    """
    Khi ADMIN_API_KEY được cấu hình trong .env (khác rỗng), bắt buộc client gửi đúng header X-Admin-Key.
    Khi để trống (mặc định dev local), cho phép truy cập trực tiếp.
    """
    expected = (request.app.state.pipeline.settings.admin_api_key or "").strip()
    if not expected:
        return
    if not x_admin_key or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(
            status_code=401,
            detail="Không có quyền thực hiện thao tác quản trị (thiếu hoặc sai X-Admin-Key).",
        )


@router.get("", response_model=list[DocumentInfo])
def list_documents(request: Request) -> list[DocumentInfo]:
    return request.app.state.store.list_documents()


@router.post(
    "/seed-sample",
    response_model=list[DocumentInfo],
    dependencies=[Depends(verify_admin_key)],
)
def seed_sample_documents(request: Request) -> list[DocumentInfo]:
    return request.app.state.pipeline.seed_sample_documents()


@router.post(
    "/seed-corpus",
    response_model=list[DocumentInfo],
    dependencies=[Depends(verify_admin_key)],
)
def seed_official_corpus(request: Request) -> list[DocumentInfo]:
    try:
        return request.app.state.pipeline.seed_official_corpus()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/import-url",
    response_model=DocumentInfo,
    dependencies=[Depends(verify_admin_key)],
)
def import_document_from_url(
    payload: DocumentImportUrlRequest, request: Request
) -> DocumentInfo:
    try:
        return request.app.state.pipeline.import_from_url(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail="Văn bản có số hiệu này đã tồn tại trong kho. Hãy bật tùy chọn 'Ghi đè nếu số hiệu đã tồn tại'.",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Không thể kết nối hoặc tải dữ liệu từ cổng pháp luật chính thống: {exc}",
        ) from exc


@router.post(
    "/upload",
    response_model=DocumentInfo,
    dependencies=[Depends(verify_admin_key)],
)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    so_hieu: str = Form(...),
    ten_van_ban: str = Form(...),
    loai_van_ban: str = Form("Nghị định"),
    linh_vuc: str = Form("giao_thong"),
    ngay_ban_hanh: str = Form(""),
    ngay_hieu_luc: str = Form(""),
    trang_thai: TrangThaiHieuLuc = Form("con_hieu_luc"),
    van_ban_thay_the: str = Form(""),
    source_url: str = Form("https://vbpl.vn"),
) -> DocumentInfo:
    if not file.filename:
        raise HTTPException(status_code=400, detail="[E-legal-rag-003] Thiếu tên file tải lên.")

    clean_so_hieu = so_hieu.strip()
    clean_ten = ten_van_ban.strip()
    if not clean_so_hieu or not clean_ten:
        raise HTTPException(
            status_code=400,
            detail="Vui lòng nhập đầy đủ Số hiệu và Tên văn bản.",
        )

    max_mb = max(1, request.app.state.pipeline.settings.max_upload_mb)
    max_bytes = max_mb * 1024 * 1024
    raw_bytes = await file.read()

    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=400,
            detail="[E-legal-rag-003] File tải lên đang rỗng, không thể trích xuất văn bản.",
        )
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Dung lượng file vượt quá giới hạn cho phép ({max_mb} MB).",
        )

    meta = DocumentCreateMeta(
        so_hieu=clean_so_hieu,
        ten_van_ban=clean_ten,
        loai_van_ban=loai_van_ban.strip(),
        linh_vuc=linh_vuc.strip(),
        ngay_ban_hanh=ngay_ban_hanh.strip(),
        ngay_hieu_luc=ngay_hieu_luc.strip(),
        trang_thai=trang_thai,
        van_ban_thay_the=van_ban_thay_the.strip(),
        source_url=source_url.strip() or "https://vbpl.vn",
    )
    try:
        return request.app.state.pipeline.ingest_document(file.filename, raw_bytes, meta)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Văn bản có số hiệu '{clean_so_hieu}' đã tồn tại trong kho với tên file khác.",
        ) from exc


@router.get("/{doc_id}/chunks", response_model=list[ChunkItem])
def get_document_chunks(
    doc_id: str,
    request: Request,
    strategy: str = Query("structure", pattern="^(structure|fixed)$"),
) -> list[ChunkItem]:
    if request.app.state.store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="[E-legal-rag-006] Không tìm thấy văn bản.")
    return request.app.state.store.list_chunks(doc_id=doc_id, strategy=strategy)


@router.patch(
    "/{doc_id}/status",
    response_model=DocumentInfo,
    dependencies=[Depends(verify_admin_key)],
)
def update_document_status(
    doc_id: str, payload: DocumentStatusUpdate, request: Request
) -> DocumentInfo:
    doc = request.app.state.pipeline.update_status(
        doc_id, payload.trang_thai, payload.van_ban_thay_the
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="[E-legal-rag-006] Không tìm thấy văn bản.")
    return doc


@router.delete(
    "/{doc_id}",
    dependencies=[Depends(verify_admin_key)],
)
def delete_document(doc_id: str, request: Request) -> dict[str, str]:
    deleted = request.app.state.pipeline.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="[E-legal-rag-006] Không tìm thấy văn bản.")
    return {"deleted": doc_id}
