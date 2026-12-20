"""Application settings, read from environment variables or a .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CallFlow CRM"
    database_url: str = "sqlite:///./data/callflow.db"
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 60 * 8
    allow_signup: bool = True  # first user becomes admin; later sign-ups are agents
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
