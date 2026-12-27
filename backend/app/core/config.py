"""Application configuration loaded from environment variables / .env."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Luminexus AI"
    environment: str = "development"
    debug: bool = False

    database_url: str = "sqlite:///./luminexus.db"
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    gemini_timeout_seconds: int = 30
    gemini_max_rounds: int = 6
    gemini_max_tool_calls: int = 12
    gemini_retries: int = 2
    demo_seed: bool = True
    upload_dir: str = "uploads"
    max_upload_mb: int = 8
    verification_mode: str = "municipal"

    smtp_enabled: bool = False
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "no-reply@luminexus.local"
    smtp_use_tls: bool = True

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()