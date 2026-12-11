from decimal import Decimal
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables (see .env.example)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "SaleSync API"
    database_url: str = "mysql+pymysql://app:app@db:3306/sales"
    # Cloud MySQL (e.g. Aiven) requires TLS. DB_SSL=true encrypts the connection;
    # DB_SSL_CA=/path/to/ca.pem additionally verifies the server certificate.
    db_ssl: bool = False
    db_ssl_ca: str = ""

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
    smtp_from: str = "SaleSync <noreply@salesync.local>"
    smtp_timeout_seconds: int = 10

    frontend_url: str = "http://localhost:3000"
    # Link to a test inbox shown in the Email log page; empty in production.
    mail_ui_url: str = ""
    # Comma-separated origins allowed to call the API from a browser,
    # e.g. "https://salesync.netlify.app".
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Demo data (users with published passwords) is for local/demo use. With it off,
    # only an initial admin is created from INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD.
    seed_demo_data: bool = True
    initial_admin_email: str = ""
    initial_admin_password: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
