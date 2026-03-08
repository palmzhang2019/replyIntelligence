from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql+asyncpg://user:password@localhost:5432/reply_intelligence"

    # YouTube
    youtube_api_key: Optional[str] = None

    # Review mode: when True, reply candidates require manual approval
    review_mode: bool = True

    # OpenAI (optional)
    openai_api_key: Optional[str] = None

    # Embedding: sentence-transformers model name or "openai"
    embedding_model: str = "all-MiniLM-L6-v2"

    # Chroma
    chroma_persist_dir: str = "./data/chroma"

    # Greeting 1/3 sampling
    greeting_sample_salt: str = "reply_intelligence_v1"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
