from fastapi import APIRouter, Request

from app.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
def health_check(request: Request) -> HealthResponse:
    pipeline = request.app.state.pipeline
    store = request.app.state.store
    docs = store.list_documents()
    struct_count = sum(d.structure_chunk_count for d in docs)
    fixed_count = sum(d.fixed_chunk_count for d in docs)
    return HealthResponse(
        status="ok",
        vector_backend=pipeline.retriever.backend,
        embedding_provider=pipeline.embedder.provider,
        reranker_provider=pipeline.reranker.provider,
        llm_provider=pipeline.llm.provider,
        crag_search_provider=pipeline.llm.crag_search_provider,
        document_count=len(docs),
        structure_chunk_count=struct_count,
        fixed_chunk_count=fixed_count,
    )
