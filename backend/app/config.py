from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    database_url: str
    migration_database_url: str
    jwt_secret: str = Field(min_length=32)
    field_key: str


@lru_cache
def get_settings() -> Settings:
    return Settings()
