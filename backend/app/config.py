"""Configuration management for the ScopePilot backend."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    ai_provider: Literal["gemini", "openai", "asi"] = Field(default="gemini")
    ai_fallback_provider: Literal["", "gemini", "openai", "asi"] = Field(default="")
    gemini_api_key: str = Field(default="")
    gemini_model: str = Field(default="gemini-3.5-flash-lite")
    asi_api_key: str = Field(default="")
    asi_model: str = Field(default="asi1")
    asi_timeout_seconds: float = Field(default=90.0, gt=0, le=300)
    openai_api_key: str = Field(default="")
    openai_model: str = Field(default="gpt-4o-mini")
    ai_timeout_seconds: float = Field(default=30.0, gt=0)
    max_request_bytes: int = Field(default=2097152, ge=1024, le=10485760)
    ai_requests_per_minute: int = Field(default=12, ge=1, le=1000)
    database_url: str = Field(default='sqlite:///./scopepilot.db')
    cookie_secure: bool = Field(default=True)
    cookie_samesite: Literal['lax', 'strict', 'none'] = 'lax'
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )

    def get_cors_origins(self) -> list[str]:
        """Return parsed list of allowed CORS origin strings."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
