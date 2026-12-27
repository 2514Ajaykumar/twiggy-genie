from typing import Literal
from urllib.parse import urlsplit
from pydantic import Field, SecretStr
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    llm_provider: Literal["groq", "gemini"] = "groq"
    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = "openai/gpt-oss-20b"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    mcp_base_url: str = "http://127.0.0.1:8000"
    llm_timeout_seconds: int = Field(45, ge=1, le=90)
    agent_max_tool_calls: int = Field(15, ge=3, le=40)
    agent_max_model_steps: int = Field(8, ge=1, le=15)
    agent_max_history_messages: int = Field(16, ge=2, le=50)
    app_env: str = "development"
    database_url: str = Field('', repr=False)
    jwt_secret: str = Field('', repr=False)
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "twiggy-genie"
    jwt_audience: str = "twiggy-genie-api"
    jwt_expiry_minutes: int = 60
    confirmation_expiry_seconds: int = 300
    allowed_origins: str = "http://localhost:5173"
    delivery_speed_kmh: float = 25.0

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins.split(",") if item.strip()]

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        if self.database_url.startswith("postgres://"):
            return self.database_url.replace("postgres://", "postgresql+psycopg://", 1)
        return self.database_url

    def validate_runtime(self) -> None:
        if not self.database_url:
            raise RuntimeError("DATABASE_URL is required")
        if self.app_env == "production" and not self.jwt_secret:
            raise RuntimeError("JWT_SECRET is required in production")
        if self.app_env == "production":
            if len(self.jwt_secret.encode()) < 32:
                raise RuntimeError("JWT_SECRET must contain at least 32 random bytes")
            if not self.cors_origins or any(
                not urlsplit(o).hostname or not o.startswith("https://") or "*" in o
                or urlsplit(o).username or o != "https://" + urlsplit(o).netloc
                for o in self.cors_origins
            ):
                raise RuntimeError("Set exact HTTPS ALLOWED_ORIGINS")
            if self.llm_provider == "groq" and not self.groq_api_key.get_secret_value().strip():
                raise RuntimeError("Missing provider credentials")
            if urlsplit(self.mcp_base_url).hostname != "127.0.0.1":
                raise RuntimeError("Production MCP must use the local service")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.validate_runtime()
    return settings
