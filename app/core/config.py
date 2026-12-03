from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    secret_key: str = "change-me-to-a-long-random-string"
    environment: str = "development"
    frontend_origin: str = "http://localhost:5173"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    cookie_secure: bool = False
    cookie_domain: str | None = None

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() in {"production", "prod"}

    database_url: str = "postgresql+asyncpg://gamevault:gamevault@localhost:5432/gamevault"
    redis_url: str = "redis://localhost:6379/0"

    rawg_api_key: str = ""
    rawg_base_url: str = "https://api.rawg.io/api"

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@gamevault.local"
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: bool = False

    supabase_url: str = ""
    supabase_service_key: str = ""
    supabase_bucket: str = "avatars"

    access_cookie_name: str = "access_token"
    refresh_cookie_name: str = "refresh_token"
    password_reset_expire_minutes: int = 60
    email_verify_expire_hours: int = 48
    auth_rate_limit_requests: int = 20
    auth_rate_limit_window_seconds: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
