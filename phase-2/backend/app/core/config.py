from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://study:study@localhost:5432/study_agent"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:3000"
    embedding_dim: int = 768  # nomic-embed-text

    # Storage / upload limits
    upload_dir: str = "uploads"
    max_upload_mb: int = 25

    # Chunking (approximate tokens; ~4 chars/token)
    chunk_target_tokens: int = 650
    chunk_overlap_tokens: int = 80

    # Ollama / embeddings
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"
    embedding_batch_size: int = 16
    embedding_max_retries: int = 3
    ollama_timeout_seconds: float = 120.0
    ollama_chat_model: str = "qwen2.5:3b"

    # Retrieval
    retrieval_top_k: int = 6
    hybrid_search: bool = True

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
