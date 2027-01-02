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

    embedding_provider: Literal["local_hash", "local_onnx", "gemini"] = "local_hash"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    local_embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    embedding_batch_delay: float = 0.0

    llm_provider: Literal["mock", "gemini", "groq", "openrouter", "ollama"] = "mock"
    llm_fallback_order: str = "groq,openrouter,ollama,mock"
    gemini_api_key: str = ""
    gemini_api_keys: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"
    query_decompose_use_llm: bool = False

    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.3-70b-instruct:free"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"

    tavily_api_key: str = ""
    serper_api_key: str = ""
    brave_search_api_key: str = ""

    reranker_provider: Literal["lexical", "jina", "cohere", "local_onnx"] = "lexical"
    jina_api_key: str = ""
    jina_rerank_model: str = "jina-reranker-v2-base-multilingual"
    cohere_api_key: str = ""
    cohere_rerank_model: str = "rerank-multilingual-v3.0"
    local_reranker_model: str = "BAAI/bge-reranker-v2-m3-int8"

    api_max_retries: int = 3
    api_retry_base_delay: float = 1.0
    llm_timeout_seconds: float = 25.0
    crag_timeout_seconds: float = 15.0

    rrf_k: int = 60
    top_k_retrieve: int = 30
    top_k_final: int = 5
    rerank_confidence_threshold: float = 0.22
    enable_parent_child_expansion: bool = True
    parent_context_max_chars: int = 2400
    enable_crag_default: bool = False

    auto_sync_enabled: bool = False
    auto_sync_interval_hours: float = 12.0
    auto_sync_max_new_docs: int = 5

    def resolve_sqlite_path(self) -> Path:
        path = Path(self.sqlite_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def get_cors_origins_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    def get_gemini_api_keys(self) -> list[str]:
        keys: list[str] = []
        raw_items = [self.gemini_api_key, *self.gemini_api_keys.split(",")]
        for item in raw_items:
            cleaned = item.strip()
            if cleaned and cleaned not in keys:
                keys.append(cleaned)
        return keys

    def get_llm_fallback_order(self) -> list[str]:
        order: list[str] = []
        for item in self.llm_fallback_order.split(","):
            cleaned = item.strip().lower()
            if cleaned and cleaned not in order:
                order.append(cleaned)
        return order


settings = Settings()
