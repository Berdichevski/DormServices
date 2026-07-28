from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="DORMSERVICES_",
        extra="ignore",
    )

    app_name: str = "DormServices"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite+aiosqlite:///./dormservices.db"
    secret_key: str = "development-only-secret-change-me"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)
    auto_create_tables: bool = True
    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
