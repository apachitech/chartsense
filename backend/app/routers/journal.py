"""Trade journal CRUD, outcome logging, and accuracy statistics."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.config import UPLOADS_DIR
from app.database import get_db
from app.models import Analysis
from app.schemas import (
    AnalysisResponse,
    JournalStats,
    OutcomeUpdateRequest,
    ValidatedTradePlan,
)
from app.services.analyzer import serialize_analysis

router = APIRouter(prefix="/api/journal", tags=["journal"])


@router.get("", response_model=list[AnalysisResponse])
def list_journal(
    signal: str | None = Query(None),
    asset_type: str | None = Query(None),
    outcome: str | None = Query(None),
    search: str | None = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> list[AnalysisResponse]:
    query = db.query(Analysis)
    if signal:
        query = query.filter(Analysis.signal == signal.upper())
    if asset_type:
        query = query.filter(Analysis.asset_type == asset_type.lower())
    if outcome:
        query = query.filter(Analysis.outcome == outcome.upper())
    if search:
        query = query.filter(Analysis.symbol.ilike(f"%{search.strip()}%"))

    rows = (
        query.order_by(desc(Analysis.created_at), desc(Analysis.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return [serialize_analysis(row) for row in rows]


@router.get("/stats", response_model=JournalStats)
def get_journal_stats(db: Session = Depends(get_db)) -> JournalStats:
    rows = db.query(Analysis).all()
    total = len(rows)
    buy_count = sum(1 for r in rows if r.signal == "BUY")
    sell_count = sum(1 for r in rows if r.signal == "SELL")
    wait_count = sum(1 for r in rows if r.signal == "WAIT")

    wins = sum(1 for r in rows if r.outcome == "WIN")
    losses = sum(1 for r in rows if r.outcome == "LOSS")
    breakeven = sum(1 for r in rows if r.outcome == "BREAKEVEN")
    skipped = sum(1 for r in rows if r.outcome == "SKIPPED")
    logged = wins + losses + breakeven + skipped

    decided = wins + losses
    win_rate = round((wins / decided) * 100.0, 1) if decided > 0 else None

    r_values = [r.actual_r for r in rows if r.actual_r is not None]
    avg_actual_r = (
        round(sum(r_values) / len(r_values), 2) if r_values else None
    )

    return JournalStats(
        total_analyses=total,
        buy_count=buy_count,
        sell_count=sell_count,
        wait_count=wait_count,
        logged_outcomes=logged,
        wins=wins,
        losses=losses,
        breakeven=breakeven,
        skipped=skipped,
        win_rate=win_rate,
        avg_actual_r=avg_actual_r,
    )


@router.get("/{analysis_id}", response_model=AnalysisResponse)
def get_journal_entry(
    analysis_id: int, db: Session = Depends(get_db)
) -> AnalysisResponse:
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return serialize_analysis(record)


@router.patch("/{analysis_id}/outcome", response_model=AnalysisResponse)
def update_journal_outcome(
    analysis_id: int,
    payload: OutcomeUpdateRequest,
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    record.outcome = payload.outcome
    record.actual_exit_price = payload.actual_exit_price
    record.outcome_notes = payload.outcome_notes.strip()

    actual_r = payload.actual_r
    if actual_r is None and payload.actual_exit_price is not None:
        plan = ValidatedTradePlan.model_validate_json(record.validated_plan_json)
        if (
            plan.entry is not None
            and plan.stop_loss is not None
            and plan.entry != plan.stop_loss
            and plan.signal in ("BUY", "SELL")
        ):
            risk = abs(plan.entry - plan.stop_loss)
            if plan.signal == "BUY":
                actual_r = round((payload.actual_exit_price - plan.entry) / risk, 2)
            else:
                actual_r = round((plan.entry - payload.actual_exit_price) / risk, 2)

    record.actual_r = actual_r
    db.commit()
    db.refresh(record)
    return serialize_analysis(record)


@router.delete("/{analysis_id}")
def delete_journal_entry(analysis_id: int, db: Session = Depends(get_db)) -> dict:
    record = db.query(Analysis).filter(Analysis.id == analysis_id).first()
    if record is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    for img in record.images:
        (UPLOADS_DIR / img.filename).unlink(missing_ok=True)

    db.delete(record)
    db.commit()
    return {"deleted": True, "id": analysis_id}
