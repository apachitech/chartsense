"""Settings endpoints for preferences and API key configuration."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import SettingsResponse, SettingsUpdateRequest
from app.services.settings_service import (
    get_effective_settings,
    to_settings_response,
    update_settings,
)

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsResponse)
def read_settings(db: Session = Depends(get_db)) -> SettingsResponse:
    return to_settings_response(get_effective_settings(db))


@router.put("", response_model=SettingsResponse)
def save_settings(
    payload: SettingsUpdateRequest, db: Session = Depends(get_db)
) -> SettingsResponse:
    return update_settings(db, payload)
