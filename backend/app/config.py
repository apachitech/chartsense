"""Application configuration loaded from .env and repository paths."""

import os
from functools import lru_cache
from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMPTS_DIR = REPO_ROOT / "prompts"
DATA_DIR = Path(os.environ.get("DATA_DIR") or (REPO_ROOT / "backend" / "data")).resolve()
UPLOADS_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "chartsense.db"
FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"


class Settings(BaseSettings):
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    vision_provider: str = "gemini"
    default_risk_percent: float = 1.0
    default_min_rr: float = 1.5
    default_timeframe: str = "1H"
    default_account_size: float = 10000.0
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 MB per image
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Live Market Context
    enable_market_context: bool = True
    twelve_data_api_key: str = ""

    # MetaTrader 5 & Execution Guardrails
    broker_provider: str = "simulated"  # "mt5" | "simulated"
    mt5_login: int | None = None

    @field_validator("mt5_login", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value):
        if value is None:
            return None
        if isinstance(value, str) and not value.strip():
            return None
        return value
    mt5_password: str = ""
    mt5_server: str = ""
    mt5_path: str = ""
    mt5_allow_live: bool = False
    max_risk_percent_cap: float = 2.0
    max_open_positions: int = 3
    max_daily_loss_percent: float = 3.0
    max_execution_slippage_pct: float = 0.5
    max_chart_price_deviation_pct: float = 3.0

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
