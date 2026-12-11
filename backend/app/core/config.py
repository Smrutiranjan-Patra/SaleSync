from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Sales & Inventory API"
    database_url: str = "mysql+pymysql://app:app@db:3306/sales"

    jwt_secret: str = "dev-only-secret-change-me-0123456789abcdef"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Orders with a total strictly above this amount need manager approval.
    approval_threshold: Decimal = Decimal("50000")
    currency: str = "INR"

    smtp_host: str = "mailpit"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_use_tls: bool = False
    smtp_from: str = "Sales & Inventory <noreply@sales.local>"
    smtp_timeout_seconds: int = 10

    frontend_url: str = "http://localhost:3000"
    mail_ui_url: str = "http://localhost:8025"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
