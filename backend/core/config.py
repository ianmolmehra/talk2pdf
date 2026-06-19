"""Application configuration via environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # App
    app_name: str = "Talk2PDF"
    debug: bool = False
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Storage
    upload_dir: Path = Path("uploads")
    chroma_dir: Path = Path("chroma_db")
    sqlite_url: str = "sqlite:///./talk2pdf.db"

    # RAG
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k_chunks: int = 6
    max_tokens: int = 2048
    temperature: float = 0.2

    # Notes
    max_note_length: int = 10_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
