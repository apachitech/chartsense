"""Chart analysis endpoint supporting single and multi-timeframe uploads."""

import json
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import AnalysisResponse, AssetType
from app.services.analyzer import run_chart_analysis

router = APIRouter(prefix="/api", tags=["analyze"])


def _parse_timeframes(raw_timeframes: str, expected_count: int) -> list[str]:
    cleaned = (raw_timeframes or "").strip()
    if not cleaned:
        return ["1H"] * expected_count

    if cleaned.startswith("["):
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, list):
                return [str(item).strip() or "1H" for item in parsed]
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=400, detail=f"Invalid timeframes JSON: {exc}"
            ) from exc

    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    if len(parts) == 1 and expected_count > 1:
        return parts * expected_count
    return parts


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze_charts(
    files: list[UploadFile] = File(...),
    timeframes: str = Form("1H"),
    asset_type: AssetType = Form("forex"),
    symbol: str = Form(...),
    account_size: float = Form(..., gt=0),
    risk_percent: float = Form(1.0, gt=0, le=25),
    provider_override: str | None = Form(None),
    include_market_context: bool = Form(True),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    tf_list = _parse_timeframes(timeframes, len(files))
    return await run_chart_analysis(
        db=db,
        files=files,
        timeframes=tf_list,
        asset_type=asset_type,
        symbol=symbol,
        account_size=account_size,
        risk_percent=risk_percent,
        provider_override=provider_override,
        include_market_context=include_market_context,
    )
