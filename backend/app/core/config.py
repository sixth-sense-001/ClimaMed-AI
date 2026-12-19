"""Application configuration management using environment variables."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Annotated

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"
DEFAULT_SQLITE_URL = f"sqlite:///{(BACKEND_DIR / 'climamed.db').as_posix()}"


def default_cors_origins() -> list[str]:
    """Return default allowed origins for local Vite dev and preview servers."""
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables and backend/.env."""

    model_config = SettingsConfigDict(
        env_file=DEFAULT_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="ClimaMed AI API")
    app_version: str = Field(default="0.2.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=True)
    api_v1_prefix: str = Field(default="/api/v1")

    database_url: str = Field(default=DEFAULT_SQLITE_URL)

    cors_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=default_cors_origins
    )

    auth_enabled: bool = Field(default=False)

    # Insight Assistant — optional OpenAI-compatible LLM endpoint.
    # When unset, the assistant uses its deterministic rule-based explainer.
    insight_llm_api_key: str | None = Field(default=None)
    insight_llm_base_url: str = Field(default="https://api.openai.com/v1")
    insight_llm_model: str = Field(default="gpt-4o-mini")
    insight_llm_timeout_seconds: float = Field(default=20.0)

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        """Accept either a JSON list string or a comma-separated origin string."""
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return default_cors_origins()
            if stripped.startswith("["):
                try:
                    parsed = json.loads(stripped)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        "Invalid JSON in CORS_ORIGINS "
                        f"({exc.msg} at position {exc.pos}). "
                        'Provide a valid JSON array such as '
                        '\'["http://localhost:5173"]\' or a comma-separated list.'
                    ) from exc
                if not isinstance(parsed, list):
                    raise ValueError(
                        "CORS_ORIGINS JSON value must be a list of origin strings."
                    )
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in stripped.split(",") if item.strip()]
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError(
            "CORS_ORIGINS must be a list of origins or a comma-separated/JSON string."
        )


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
