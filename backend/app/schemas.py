from typing import Literal

from pydantic import BaseModel, Field

TrangThaiHieuLuc = Literal["con_hieu_luc", "het_hieu_luc", "sua_doi"]
SearchMode = Literal["hybrid", "naive"]


class LegalDomainInfo(BaseModel):
    domain_id: str
    name: str
    representative_laws: str
    description: str
    document_count: int = 0
    chunk_count: int = 0


class OfficialCatalogItem(BaseModel):
    catalog_id: str
    domain_id: str
    so_hieu: str
    ten_van_ban: str
    loai_van_ban: str
    ngay_ban_hanh: str
    ngay_hieu_luc: str
    trang_thai: TrangThaiHieuLuc = "con_hieu_luc"
    url: str
    in_local_corpus: bool = False
    already_loaded: bool = False


class DocumentCreateMeta(BaseModel):
    so_hieu: str = Field(..., examples=["168/2024/NĐ-CP"])
    ten_van_ban: str = Field(..., examples=["Nghị định 168/2024/NĐ-CP về xử phạt VPHC giao thông đường bộ"])
    loai_van_ban: str = "Nghị định"
    linh_vuc: str = "giao_thong"
    ngay_ban_hanh: str = ""
    ngay_hieu_luc: str = ""
    trang_thai: TrangThaiHieuLuc = "con_hieu_luc"
    van_ban_thay_the: str = ""
    source_url: str = "https://vbpl.vn"


class DocumentInfo(DocumentCreateMeta):
    doc_id: str
    filename: str
    structure_chunk_count: int = 0
    fixed_chunk_count: int = 0
    created_at: str


class DocumentStatusUpdate(BaseModel):
    trang_thai: TrangThaiHieuLuc
    van_ban_thay_the: str = ""


class DocumentImportUrlRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=2000)
    so_hieu: str = ""
    ten_van_ban: str = ""
    loai_van_ban: str = ""
    linh_vuc: str = "giao_thong"
    ngay_ban_hanh: str = ""
    ngay_hieu_luc: str = ""
    trang_thai: TrangThaiHieuLuc = "con_hieu_luc"
    van_ban_thay_the: str = ""
    replace_existing: bool = False


class ChunkItem(BaseModel):
    chunk_id: str
    doc_id: str
    strategy: Literal["structure", "fixed"]
    so_hieu: str
    ten_van_ban: str
    linh_vuc: str = "giao_thong"
    chuong: str = ""
    dieu: str = ""
    khoan: str = ""
    trang_thai: TrangThaiHieuLuc = "con_hieu_luc"
    source_url: str = ""
    is_table: bool = False
    chunk_index: int = 0
    content: str


class RetrievedChunkScore(BaseModel):
    chunk_id: str
    doc_id: str
    so_hieu: str
    ten_van_ban: str
    linh_vuc: str = "giao_thong"
    dieu: str = ""
    khoan: str = ""
    trang_thai: str = "con_hieu_luc"
    source_url: str = ""
    is_table: bool = False
    content: str
    bm25_score: float = 0.0
    vector_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float = 0.0


class Citation(BaseModel):
    index: int
    chunk_id: str
    so_hieu: str
    ten_van_ban: str
    linh_vuc: str = "giao_thong"
    dieu: str = ""
    khoan: str = ""
    trang_thai: str = "con_hieu_luc"
    source_url: str = ""
    excerpt: str
    score: float = 0.0


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=3000)
    linh_vuc: str = ""
    loai_van_ban: str = ""
    only_effective: bool = True
    top_k: int = Field(default=8, ge=1, le=20)


class SearchResponse(BaseModel):
    query: str
    total: int = 0
    citations: list[Citation] = Field(default_factory=list)
    latency_ms: float = 0.0


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=3000)
    mode: SearchMode = "hybrid"
    linh_vuc: str = ""
    only_effective: bool = True
    enable_crag: bool | None = None
    top_k: int | None = Field(default=None, ge=1, le=12)


class ChatResponse(BaseModel):
    answer: str
    mode: SearchMode
    refused: bool = False
    used_crag: bool = False
    is_scenario: bool = False
    sub_queries: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunkScore] = Field(default_factory=list)
    latency_ms: float = 0.0
    llm_provider: str = "mock"
    disclaimer: str = (
        "Lưu ý: Thông tin chỉ mang tính chất hỗ trợ tra cứu và đối chiếu căn cứ pháp lý sơ bộ, "
        "không thay thế tư vấn pháp lý chính thức của luật sư hoặc cơ quan có thẩm quyền."
    )


class CompareRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=3000)
    linh_vuc: str = ""
    only_effective: bool = True
    top_k: int = Field(default=5, ge=1, le=10)


class CompareResponse(BaseModel):
    query: str
    naive: ChatResponse
    hybrid: ChatResponse


class HealthResponse(BaseModel):
    status: str = "ok"
    vector_backend: str
    embedding_provider: str
    reranker_provider: str
    llm_provider: str
    crag_search_provider: str = "gemini_grounding"
    document_count: int
    structure_chunk_count: int
    fixed_chunk_count: int

class EvalMetricSet(BaseModel):
    recall_at_5: float = 0.0
    mrr: float = 0.0
    ndcg_at_5: float = 0.0
    refusal_accuracy: float = 0.0
    avg_latency_ms: float = 0.0
    # Tùy chọn — tự động hiển thị trên UI khi run_ablation.py bổ sung chỉ số Generation
    faithfulness: float | None = None
    answer_relevancy: float | None = None
    citation_accuracy: float | None = None


class EvalResultsResponse(BaseModel):
    dataset: str
    num_questions: int
    updated_at: str
    results: dict[str, EvalMetricSet]


class SyncRunInfo(BaseModel):
    sync_id: int
    trigger: str
    status: str
    checked_at: str
    added_count: int
    skipped_count: int
    failed_count: int
    summary: str
    details_json: str = "{}"


class SyncStatusResponse(BaseModel):
    enabled: bool
    interval_hours: float
    max_new_docs: int
    running: bool
    last_run: SyncRunInfo | None = None
    recent_runs: list[SyncRunInfo] = Field(default_factory=list)