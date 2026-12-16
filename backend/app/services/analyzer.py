"""Orchestrates chart image ingestion, live market context, LLM analysis, validation, sizing, and persistence."""

import json
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.brokers import get_broker_adapter
from app.config import UPLOADS_DIR, get_settings
from app.models import Analysis, AnalysisImage
from app.providers import get_vision_provider
from app.providers.base import ChartImageInput, ProviderError
from app.schemas import (
    AnalysisImageOut,
    AnalysisResponse,
    AssetType,
    MarketContextData,
    PositionSizingResult,
    RawTradePlan,
    ValidatedTradePlan,
)
from app.services.deriv import is_deriv_synthetic
from app.services.market_context import fetch_market_context
from app.services.prompt_builder import build_analysis_prompt
from app.services.settings_service import get_effective_settings
from app.services.sizing import calculate_position_sizing
from app.services.validator import validate_trade_plan

DISCLAIMER_TEXT = (
    "Educational analysis & Demo-first MT5 execution only — NOT financial advice. "
    "Image-based analysis can misread prices or market context. Always verify quotes and risk limits."
)

ALLOWED_MIME_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
}


def serialize_analysis(record: Analysis) -> AnalysisResponse:
    plan = ValidatedTradePlan.model_validate_json(record.validated_plan_json)
    sizing = PositionSizingResult.model_validate_json(record.sizing_json)
    market_context = (
        MarketContextData.model_validate_json(record.market_context_json)
        if record.market_context_json
        else None
    )
    timeframes = json.loads(record.timeframes_json)
    images = [
        AnalysisImageOut(
            id=img.id,
            timeframe=img.timeframe,
            url=f"/uploads/{img.filename}",
            mime_type=img.mime_type,
            sort_order=img.sort_order,
        )
        for img in record.images
    ]
    return AnalysisResponse(
        id=record.id,
        created_at=record.created_at,
        asset_type=record.asset_type,  # type: ignore[arg-type]
        symbol=record.symbol,
        primary_timeframe=record.primary_timeframe,
        timeframes=timeframes,
        account_size=record.account_size,
        risk_percent=record.risk_percent,
        min_rr=record.min_rr,
        provider_name=record.provider_name,
        plan=plan,
        sizing=sizing,
        market_context=market_context,
        images=images,
        outcome=record.outcome,  # type: ignore[arg-type]
        actual_exit_price=record.actual_exit_price,
        actual_r=record.actual_r,
        outcome_notes=record.outcome_notes,
        disclaimer=DISCLAIMER_TEXT,
    )


async def run_chart_analysis(
    db: Session,
    files: list[UploadFile],
    timeframes: list[str],
    asset_type: AssetType,
    symbol: str,
    account_size: float,
    risk_percent: float,
    provider_override: str | None = None,
    include_market_context: bool = True,
) -> AnalysisResponse:
    if not files or len(files) > 3:
        raise HTTPException(
            status_code=400,
            detail="Please upload between 1 and 3 chart screenshots.",
        )

    if len(timeframes) != len(files):
        raise HTTPException(
            status_code=400,
            detail="Timeframes count must match uploaded image count.",
        )

    env = get_settings()
    effective = get_effective_settings(db)
    min_rr = float(effective["default_min_rr"])
    provider_name = (provider_override or effective["vision_provider"]).strip().lower()

    image_inputs: list[ChartImageInput] = []
    saved_files: list[tuple[str, str, str, int]] = []  # (filename, mime, tf, sort_order)

    try:
        for idx, (upload, tf) in enumerate(zip(files, timeframes)):
            content_type = (upload.content_type or "image/png").lower()
            if content_type not in ALLOWED_MIME_TYPES:
                ext = Path(upload.filename or "").suffix.lower()
                ext_to_mime = {
                    ".png": "image/png",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".webp": "image/webp",
                }
                if ext in ext_to_mime:
                    content_type = ext_to_mime[ext]
                else:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Unsupported file type '{content_type}'. Use PNG, JPEG, or WEBP.",
                    )

            raw_bytes = await upload.read()
            if not raw_bytes:
                raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
            if len(raw_bytes) > env.max_upload_bytes:
                raise HTTPException(
                    status_code=400,
                    detail="Uploaded image exceeds the 10 MB size limit.",
                )

            ext = ALLOWED_MIME_TYPES[content_type]
            stored_name = f"{uuid.uuid4().hex}{ext}"
            UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
            (UPLOADS_DIR / stored_name).write_bytes(raw_bytes)

            clean_tf = tf.strip() or effective["default_timeframe"]
            image_inputs.append(
                ChartImageInput(
                    data=raw_bytes,
                    mime_type=content_type,
                    timeframe=clean_tf,
                    filename=upload.filename or stored_name,
                )
            )
            saved_files.append((stored_name, content_type, clean_tf, idx))

        cleaned_tfs = [item[2] for item in saved_files]

        market_ctx: MarketContextData | None = None
        if include_market_context and effective["enable_market_context"]:
            broker = get_broker_adapter(effective["broker_provider"])
            market_ctx = await fetch_market_context(
                asset_type=asset_type,
                symbol=symbol,
                timeframe=cleaned_tfs[0],
                broker=broker,
            )

        prompt = build_analysis_prompt(
            asset_type=asset_type,
            symbol=symbol,
            timeframes=cleaned_tfs,
            account_size=account_size,
            risk_percent=risk_percent,
            min_rr=min_rr,
            market_context=market_ctx,
        )

        provider = get_vision_provider(
            provider_name=provider_name,
            api_key=effective["gemini_api_key"],
            model=effective["gemini_model"],
        )
        raw_dict = await provider.analyze_charts(
            images=image_inputs,
            prompt=prompt,
            context={
                "asset_type": asset_type,
                "symbol": symbol,
                "timeframes": cleaned_tfs,
                "account_size": account_size,
                "risk_percent": risk_percent,
                "min_rr": min_rr,
            },
        )
        raw_plan = RawTradePlan.model_validate(raw_dict)
    except HTTPException:
        for stored_name, _, _, _ in saved_files:
            (UPLOADS_DIR / stored_name).unlink(missing_ok=True)
        raise
    except ProviderError as exc:
        for stored_name, _, _, _ in saved_files:
            (UPLOADS_DIR / stored_name).unlink(missing_ok=True)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        for stored_name, _, _, _ in saved_files:
            (UPLOADS_DIR / stored_name).unlink(missing_ok=True)
        raise HTTPException(
            status_code=500, detail=f"Failed to analyze chart: {exc}"
        ) from exc

    # Avoid cross-checking mock deterministic prices against shifting live market prices unless live provider
    check_live_price = (
        market_ctx.live_price
        if market_ctx is not None and provider.name != "mock"
        else None
    )

    validated_plan = validate_trade_plan(
        raw_plan,
        min_rr=min_rr,
        asset_type=asset_type,
        symbol=symbol,
        live_price=check_live_price,
        max_price_deviation_pct=env.max_chart_price_deviation_pct,
        high_impact_imminent=bool(market_ctx and market_ctx.high_impact_imminent),
    )
    broker_quote = None
    try:
        active_broker = get_broker_adapter(effective["broker_provider"])
        st = active_broker.get_status()
        if st.connected:
            broker_quote = active_broker.get_quote(symbol)
    except Exception:
        broker_quote = None

    sizing = calculate_position_sizing(
        asset_type=asset_type,
        symbol=symbol,
        account_size=account_size,
        risk_percent=risk_percent,
        entry=validated_plan.entry,
        stop_loss=validated_plan.stop_loss,
        take_profit=validated_plan.take_profit,
        broker_quote=broker_quote,
    )

    stored_symbol = (
        symbol.strip() if is_deriv_synthetic(symbol) else symbol.upper().strip()
    )

    record = Analysis(
        asset_type=asset_type,
        symbol=stored_symbol,
        primary_timeframe=cleaned_tfs[0],
        timeframes_json=json.dumps(cleaned_tfs),
        account_size=account_size,
        risk_percent=risk_percent,
        min_rr=min_rr,
        provider_name=provider.name,
        signal=validated_plan.signal,
        confidence=validated_plan.confidence,
        trend=validated_plan.trend,
        raw_model_json=raw_plan.model_dump_json(),
        validated_plan_json=validated_plan.model_dump_json(),
        sizing_json=sizing.model_dump_json(),
        market_context_json=market_ctx.model_dump_json() if market_ctx else None,
        outcome="PENDING",
    )
    for stored_name, mime_type, tf, order in saved_files:
        record.images.append(
            AnalysisImage(
                timeframe=tf,
                filename=stored_name,
                mime_type=mime_type,
                sort_order=order,
            )
        )

    db.add(record)
    db.commit()
    db.refresh(record)
    return serialize_analysis(record)
