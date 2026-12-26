from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    sqlite_path: str = "data/legal_rag.db"

    vector_backend: Literal["memory", "qdrant"] = "memory"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "legal_chunks"

    admin_api_key: str = ""
    max_upload_mb: int = 20

    embedding_provider: Literal["local_hash", "gemini"] = "local_hash"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768

    llm_provider: Literal["mock", "gemini"] = "mock"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    reranker_provider: Literal["lexical", "jina"] = "lexical"
    jina_api_key: str = ""
    jina_rerank_model: str = "jina-reranker-v2-base-multilingual"

    api_max_retries: int = 3
    api_retry_base_delay: float = 1.0

    rrf_k: int = 60
    top_k_retrieve: int = 20
    top_k_final: int = 5
    rerank_confidence_threshold: float = 0.22
    enable_crag_default: bool = False

    def resolve_sqlite_path(self) -> Path:
        path = Path(self.sqlite_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def get_cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
