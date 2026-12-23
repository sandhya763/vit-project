"""Settings, read from environment variables prefixed SEALEDPAPER_ (or a .env file)."""
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SEALEDPAPER_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://sealedpaper:change-me@localhost:5432/sealedpaper"
    storage_dir: Path = Path("var/documents")
    paper_source_dir: Path = Path("var/papers")
    jwt_secret: str = ""
    jwt_audience: str = "sealedpaper-pdf"
    jwt_issuer: str = "sealedpaper-auth"
    margin_mm: float = Field(18.0, ge=15, le=40)
    max_verify_upload_bytes: int = 25_000_000
    extra_font_paths: str = ""  # comma-separated .ttf files appended to the fallback chain


@lru_cache
def get_settings() -> Settings:
    return Settings()
