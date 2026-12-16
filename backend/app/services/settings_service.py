"""Settings service merging .env defaults with SQLite overrides."""

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AppSetting
from app.schemas import SettingsResponse, SettingsUpdateRequest


def mask_secret(secret: str) -> str:
    cleaned = secret.strip()
    if not cleaned or cleaned == "your_gemini_api_key_here":
        return ""
    if len(cleaned) <= 8:
        return "*" * len(cleaned)
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def get_effective_settings(db: Session) -> dict:
    env = get_settings()
    rows = {row.key: row.value for row in db.query(AppSetting).all()}

    api_key = rows.get("gemini_api_key", env.gemini_api_key).strip()
    if api_key == "your_gemini_api_key_here":
        api_key = ""

    raw_mkt = rows.get("enable_market_context")
    enable_mkt = (
        raw_mkt.lower() == "true"
        if raw_mkt is not None
        else env.enable_market_context
    )

    return {
        "vision_provider": rows.get("vision_provider", env.vision_provider),
        "gemini_model": rows.get("gemini_model", env.gemini_model),
        "gemini_api_key": api_key,
        "default_risk_percent": float(
            rows.get("default_risk_percent", env.default_risk_percent)
        ),
        "default_min_rr": float(rows.get("default_min_rr", env.default_min_rr)),
        "default_timeframe": rows.get("default_timeframe", env.default_timeframe),
        "default_account_size": float(
            rows.get("default_account_size", env.default_account_size)
        ),
        "enable_market_context": enable_mkt,
        "broker_provider": rows.get("broker_provider", env.broker_provider),
        "mt5_allow_live": env.mt5_allow_live,
    }


def to_settings_response(effective: dict) -> SettingsResponse:
    key = effective["gemini_api_key"]
    return SettingsResponse(
        vision_provider=effective["vision_provider"],
        gemini_model=effective["gemini_model"],
        has_api_key=bool(key),
        api_key_masked=mask_secret(key),
        default_risk_percent=effective["default_risk_percent"],
        default_min_rr=effective["default_min_rr"],
        default_timeframe=effective["default_timeframe"],
        default_account_size=effective["default_account_size"],
        enable_market_context=effective["enable_market_context"],
        broker_provider=effective["broker_provider"],
        mt5_allow_live=effective["mt5_allow_live"],
    )


def _upsert(db: Session, key: str, value: str) -> None:
    row = db.query(AppSetting).filter(AppSetting.key == key).first()
    if row is None:
        db.add(AppSetting(key=key, value=value))
    else:
        row.value = value


def update_settings(db: Session, payload: SettingsUpdateRequest) -> SettingsResponse:
    if payload.vision_provider is not None:
        _upsert(db, "vision_provider", payload.vision_provider)
    if payload.gemini_model is not None:
        _upsert(db, "gemini_model", payload.gemini_model.strip())
    if payload.clear_api_key:
        _upsert(db, "gemini_api_key", "")
    elif payload.gemini_api_key is not None and payload.gemini_api_key.strip():
        _upsert(db, "gemini_api_key", payload.gemini_api_key.strip())
    if payload.default_risk_percent is not None:
        _upsert(db, "default_risk_percent", str(payload.default_risk_percent))
    if payload.default_min_rr is not None:
        _upsert(db, "default_min_rr", str(payload.default_min_rr))
    if payload.default_timeframe is not None:
        _upsert(db, "default_timeframe", payload.default_timeframe.strip())
    if payload.default_account_size is not None:
        _upsert(db, "default_account_size", str(payload.default_account_size))
    if payload.enable_market_context is not None:
        _upsert(
            db,
            "enable_market_context",
            "true" if payload.enable_market_context else "false",
        )
    if payload.broker_provider is not None:
        _upsert(db, "broker_provider", payload.broker_provider)

    db.commit()
    return to_settings_response(get_effective_settings(db))
