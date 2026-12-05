from functools import lru_cache
from pathlib import Path

from cryptography.fernet import Fernet
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str
    query_database_url: str  # read-only role that runs model-written SQL
    jwt_secret: str = Field(min_length=32)
    field_key: str
    anthropic_api_key: str | None = None  # optional: LLM features are off without it
    llm_model: str = "claude-opus-5-5"

    @field_validator("field_key")
    @classmethod
    def _fernet_key(cls, value: str) -> str:
        try:
            Fernet(value)
        except ValueError:
            raise ValueError("FIELD_KEY must be a Fernet key (32 url-safe base64 bytes)") from None
        return value


class MigrationSettings(BaseSettings):
    """Owner credentials are only needed by Alembic; the API never receives them."""

    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    migration_database_url: str


@lru_cache
def get_settings() -> Settings:
    return Settings()
