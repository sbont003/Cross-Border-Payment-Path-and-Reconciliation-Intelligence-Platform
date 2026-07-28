"""Application configuration."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Cross-Border Payment Path Intelligence"
    api_prefix: str = "/api/v1"
    secret_key: str = "dev-secret-change-in-production-payment-path-intel"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    database_url: str = "postgresql+psycopg2://pay:pay@localhost:5432/payment_path"
    database_url_fallback: str = "sqlite:///./payment_path.db"
    use_sqlite: bool = True

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_payment_topic: str = "payments.events"
    kafka_dlq_topic: str = "payments.events.dlq"
    kafka_enabled: bool = False

    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:8000"

    @property
    def sqlalchemy_url(self) -> str:
        return self.database_url_fallback if self.use_sqlite else self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
