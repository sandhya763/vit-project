"""Environment-based settings. No credential has a default value."""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SealedPaper"
    environment: Literal["development", "test", "production"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    api_prefix: str = "/api/v1"

    database_url: SecretStr
    db_pool_size: int = 5
    db_max_overflow: int = 10

    cors_origins: Annotated[list[str], NoDecode] = []
    enable_docs: bool = True
    enable_demo_endpoints: bool = False
    ws_queue_size: int = 100

    @field_validator("cors_origins", mode="before")
    @classmethod
    def split_origins(cls, value):
        if isinstance(value, str):
            return [item.strip().rstrip("/") for item in value.split(",") if item.strip()]
        return value

    @field_validator("database_url")
    @classmethod
    def require_postgres(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().startswith("postgresql+psycopg://"):
            raise ValueError("DATABASE_URL must start with postgresql+psycopg://")
        return value

    @model_validator(mode="after")
    def check_safety(self):
        if "*" in self.cors_origins:
            raise ValueError("CORS_ORIGINS must list explicit origins, not '*'")
        if self.environment == "production" and self.enable_demo_endpoints:
            raise ValueError("ENABLE_DEMO_ENDPOINTS must be false in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
