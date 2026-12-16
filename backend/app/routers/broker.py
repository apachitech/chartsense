"""Live market context and MT5 broker endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.brokers import get_broker_adapter
from app.brokers.base import BrokerError
from app.database import get_db
from app.models import ExecutionOrder
from app.schemas import (
    AssetType,
    BrokerPosition,
    BrokerQuote,
    BrokerStatus,
    MarketContextData,
    OrderAuditOut,
    OrderExecuteRequest,
)
from app.services.execution_guard import execute_broker_order, serialize_order
from app.services.market_context import fetch_market_context
from app.services.settings_service import get_effective_settings

router = APIRouter(prefix="/api", tags=["broker-and-context"])


def _active_broker(db: Session):
    effective = get_effective_settings(db)
    return get_broker_adapter(effective["broker_provider"])


@router.get(
    "/market-context/{asset_type}/{symbol}",
    response_model=MarketContextData,
)
async def read_market_context(
    asset_type: AssetType,
    symbol: str,
    timeframe: str = Query("1H"),
    db: Session = Depends(get_db),
) -> MarketContextData:
    broker = _active_broker(db)
    return await fetch_market_context(
        asset_type=asset_type,
        symbol=symbol,
        timeframe=timeframe,
        broker=broker,
    )


@router.get("/broker/status", response_model=BrokerStatus)
def read_broker_status(db: Session = Depends(get_db)) -> BrokerStatus:
    return _active_broker(db).get_status()


@router.get("/broker/quote/{symbol}", response_model=BrokerQuote)
def read_broker_quote(symbol: str, db: Session = Depends(get_db)) -> BrokerQuote:
    try:
        return _active_broker(db).get_quote(symbol)
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/broker/positions", response_model=list[BrokerPosition])
def read_broker_positions(db: Session = Depends(get_db)) -> list[BrokerPosition]:
    try:
        return _active_broker(db).get_positions()
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/broker/orders", response_model=list[OrderAuditOut])
def read_execution_orders(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[OrderAuditOut]:
    rows = (
        db.query(ExecutionOrder)
        .order_by(desc(ExecutionOrder.created_at), desc(ExecutionOrder.id))
        .limit(limit)
        .all()
    )
    return [serialize_order(row) for row in rows]


@router.post("/broker/execute", response_model=OrderAuditOut)
def execute_order(
    payload: OrderExecuteRequest,
    db: Session = Depends(get_db),
) -> OrderAuditOut:
    broker = _active_broker(db)
    return execute_broker_order(db=db, broker=broker, req=payload)


@router.post("/broker/positions/{ticket}/close")
def close_position(ticket: int, db: Session = Depends(get_db)) -> dict:
    try:
        result = _active_broker(db).close_position(ticket)
        row = (
            db.query(ExecutionOrder)
            .filter(ExecutionOrder.ticket == ticket, ExecutionOrder.status == "FILLED")
            .first()
        )
        if row is not None:
            row.status = "CLOSED"
            db.commit()
        return result
    except BrokerError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
