from fastapi import APIRouter, Request

from app.schemas import (
    ChatRequest,
    ChatResponse,
    CompareRequest,
    CompareResponse,
    SearchRequest,
    SearchResponse,
)

router = APIRouter(tags=["Chat & Compare"])


@router.post("/search", response_model=SearchResponse)
async def search_clauses(payload: SearchRequest, request: Request) -> SearchResponse:
    return await request.app.state.pipeline.search(payload)


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
    return await request.app.state.pipeline.answer(payload)


@router.post("/compare", response_model=CompareResponse)
async def compare(payload: CompareRequest, request: Request) -> CompareResponse:
    return await request.app.state.pipeline.compare(
        query=payload.query,
        only_effective=payload.only_effective,
        top_k=payload.top_k,
        linh_vuc=payload.linh_vuc,
    )
