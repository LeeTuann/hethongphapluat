import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_chat, routes_documents, routes_eval, routes_health
from app.config import settings
from app.db.store import MetadataStore
from app.rag.pipeline import LegalRAGPipeline
from app.rag.sync_service import run_periodic_sync_loop


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        store = MetadataStore(settings.resolve_sqlite_path())
        pipeline = LegalRAGPipeline(settings=settings, store=store)
        app.state.store = store
        app.state.pipeline = pipeline
        sync_task: asyncio.Task | None = None
        if settings.auto_sync_enabled:
            sync_task = asyncio.create_task(
                run_periodic_sync_loop(
                    pipeline,
                    interval_hours=settings.auto_sync_interval_hours,
                    max_new_docs=settings.auto_sync_max_new_docs,
                )
            )
        try:
            yield
        finally:
            if sync_task is not None:
                sync_task.cancel()
                try:
                    await sync_task
                except asyncio.CancelledError:
                    pass

    app = FastAPI(
        title="VN Legal Hybrid RAG API",
        description="API tra cứu, phân tích tình huống và hỏi đáp văn bản pháp luật Việt Nam ứng dụng Hybrid RAG.",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origins_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(routes_health.router, prefix="/api")
    app.include_router(routes_documents.router, prefix="/api")
    app.include_router(routes_chat.router, prefix="/api")
    app.include_router(routes_eval.router, prefix="/api")

    return app


app = create_app()
