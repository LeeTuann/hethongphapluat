from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile

from app.schemas import (
    ChunkItem,
    DocumentCreateMeta,
    DocumentInfo,
    DocumentStatusUpdate,
    TrangThaiHieuLuc,
)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("", response_model=list[DocumentInfo])
def list_documents(request: Request) -> list[DocumentInfo]:
    return request.app.state.store.list_documents()


@router.post("/seed-sample", response_model=list[DocumentInfo])
def seed_sample_documents(request: Request) -> list[DocumentInfo]:
    return request.app.state.pipeline.seed_sample_documents()


@router.post("/upload", response_model=DocumentInfo)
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
        raise HTTPException(status_code=400, detail="Thiếu tên file tải lên.")
    raw_bytes = await file.read()
    meta = DocumentCreateMeta(
        so_hieu=so_hieu.strip(),
        ten_van_ban=ten_van_ban.strip(),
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


@router.get("/{doc_id}/chunks", response_model=list[ChunkItem])
def get_document_chunks(
    doc_id: str,
    request: Request,
    strategy: str = Query("structure", pattern="^(structure|fixed)$"),
) -> list[ChunkItem]:
    if request.app.state.store.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
    return request.app.state.store.list_chunks(doc_id=doc_id, strategy=strategy)


@router.patch("/{doc_id}/status", response_model=DocumentInfo)
def update_document_status(
    doc_id: str, payload: DocumentStatusUpdate, request: Request
) -> DocumentInfo:
    doc = request.app.state.pipeline.update_status(
        doc_id, payload.trang_thai, payload.van_ban_thay_the
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
    return doc


@router.delete("/{doc_id}")
def delete_document(doc_id: str, request: Request) -> dict[str, str]:
    deleted = request.app.state.pipeline.delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Không tìm thấy văn bản.")
    return {"deleted": doc_id}
