"""Application settings, loaded from environment variables and backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Ticker Terminal API"
    version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"
    # "text" for a terminal, "json" (one object per line) for log tools; Docker uses json.
    log_format: Literal["text", "json"] = "text"
    # Origins allowed to call the API from a browser (the Vite dev server).
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Database. SQLite file next to the backend by default; Postgres in Phase 7.
    database_url: str = f"sqlite:///{BACKEND_DIR / 'ticker_terminal.db'}"
    # Background jobs (orders, alerts, snapshots, screener). Off for the API
    # container in Docker, where a separate worker process runs them; off in tests.
    enable_jobs: bool = True
    # Shared cache. Empty: each process keeps its own in-memory cache.
    redis_url: str = ""
    # "live" uses Yahoo/Finnhub/SEC/FRED; "fake" uses made-up data with no network
    # (end-to-end tests and offline demos).
    data_provider: Literal["live", "fake"] = "live"

    # API keys (used from Phase 1 / Phase 3). Never commit real values.
    finnhub_api_key: str = ""
    fred_api_key: str = ""
    sec_user_agent: str = ""

    @model_validator(mode="after")
    def _demo_uses_its_own_database(self) -> "Settings":
        """Fake data never touches the real paper account.

        With DATA_PROVIDER=fake and no DATABASE_URL, a separate demo database is
        used. Otherwise the order and alert jobs would fill real pending orders
        and fire real alerts at made-up prices.
        """
        if self.data_provider == "fake" and "database_url" not in self.model_fields_set:
            self.database_url = f"sqlite:///{BACKEND_DIR / 'ticker_terminal_demo.db'}"
        return self


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read the environment once)."""
    return Settings()
