from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "Cross-Asset Risk & Regime Intelligence API"
    cors_origins: str = "http://localhost:3000"
    data_dir: Path = Path(__file__).resolve().parents[2] / "data"
    analytics_workers: int = Field(2, ge=1, le=8)
    analytics_queue: int = Field(8, ge=1, le=64)
    analytics_sync_slots: int = Field(4, ge=1, le=32)
    analytics_cache_bytes: int = Field(32_000_000, ge=0, le=256_000_000)
    analytics_timeout_seconds: float = Field(120, ge=.1, le=3600)
    analytics_retention_seconds: int = Field(900, ge=30, le=86400)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()

