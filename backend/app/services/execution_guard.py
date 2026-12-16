"""Hard server-side safety guardrails and audit log for MT5 / simulated order execution."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.brokers.base import BrokerAdapter, BrokerError
from app.config import get_settings
from app.models import ExecutionOrder
from app.schemas import BrokerQuote, OrderAuditOut, OrderExecuteRequest


def serialize_order(row: ExecutionOrder) -> OrderAuditOut:
    return OrderAuditOut(
        id=row.id,
        created_at=row.created_at,
        analysis_id=row.analysis_id,
        idempotency_key=row.idempotency_key,
        broker_name=row.broker_name,
        account_mode=row.account_mode,
        symbol=row.symbol,
        side=row.side,
        order_type=row.order_type,
        volume=row.volume,
        requested_price=row.requested_price,
        executed_price=row.executed_price,
        stop_loss=row.stop_loss,
        take_profit=row.take_profit,
        ticket=row.ticket,
        status=row.status,
        error_message=row.error_message,
        confirmed_by_user=row.confirmed_by_user,
    )


def _record_rejection(
    db: Session,
    req: OrderExecuteRequest,
    broker_name: str,
    account_mode: str,
    reason: str,
    status_code: int = 400,
) -> None:
    row = ExecutionOrder(
        analysis_id=req.analysis_id,
        idempotency_key=req.idempotency_key,
        broker_name=broker_name,
        account_mode=account_mode,
        symbol=req.symbol.upper().strip(),
        side=req.side,
        order_type=req.order_type,
        volume=req.volume,
        requested_price=req.entry_price,
        executed_price=None,
        stop_loss=req.stop_loss,
        take_profit=req.take_profit,
        ticket=None,
        status="REJECTED",
        error_message=reason,
        confirmed_by_user=req.confirmed_by_user,
    )
    db.add(row)
    db.commit()
    raise HTTPException(status_code=status_code, detail=reason)


def execute_broker_order(
    db: Session, broker: BrokerAdapter, req: OrderExecuteRequest
) -> OrderAuditOut:
    """Validate all safety guardrails, submit order to broker, and persist audit log."""
    settings = get_settings()

    # 1. Idempotency check
    existing = (
        db.query(ExecutionOrder)
        .filter(ExecutionOrder.idempotency_key == req.idempotency_key)
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate order request (idempotency_key '{req.idempotency_key}' already processed with status {existing.status}).",
        )

    status = broker.get_status()
    account_mode = status.account_mode

    # 2. Human-in-the-loop confirmation required
    if not req.confirmed_by_user:
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            "Explicit human confirmation (confirmed_by_user=true) is required before sending any order.",
            400,
        )

    # 3. Actionable BUY/SELL only
    if req.side not in ("BUY", "SELL"):
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            "Cannot execute a WAIT signal. Only BUY or SELL orders can be submitted.",
            400,
        )

    # 4. Mandatory Stop Loss side validation
    if req.side == "BUY":
        if req.stop_loss >= req.entry_price:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Invalid BUY stop_loss ({req.stop_loss} must be below entry {req.entry_price}).",
                400,
            )
        if req.take_profit is not None and req.take_profit <= req.entry_price:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Invalid BUY take_profit ({req.take_profit} must be above entry {req.entry_price}).",
                400,
            )
    else:
        if req.stop_loss <= req.entry_price:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Invalid SELL stop_loss ({req.stop_loss} must be above entry {req.entry_price}).",
                400,
            )
        if req.take_profit is not None and req.take_profit >= req.entry_price:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Invalid SELL take_profit ({req.take_profit} must be below entry {req.entry_price}).",
                400,
            )

    # 5. Connection & Demo-only Live-Account Safety Lock
    if not status.connected:
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            status.error or "Broker terminal is not connected.",
            503,
        )

    if account_mode == "LIVE" and not settings.mt5_allow_live:
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            "SAFETY LOCK: Connected MT5 account is LIVE (real money) and MT5_ALLOW_LIVE=false. Switch to a Demo account or set MT5_ALLOW_LIVE=true in .env.",
            403,
        )

    # 6. Risk % hard cap
    if req.risk_percent > settings.max_risk_percent_cap:
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            f"Requested risk {req.risk_percent:.2f}% exceeds server max_risk_percent_cap ({settings.max_risk_percent_cap:.2f}%).",
            400,
        )

    # 7. Max open positions cap
    if status.open_positions_count >= settings.max_open_positions:
        _record_rejection(
            db,
            req,
            broker.name,
            account_mode,
            f"Open positions ({status.open_positions_count}) reached max_open_positions ({settings.max_open_positions}).",
            400,
        )

    # 8. Daily loss circuit breaker
    if status.balance > 0 and status.daily_pnl < 0:
        loss_pct = abs(status.daily_pnl) / status.balance * 100.0
        if loss_pct >= settings.max_daily_loss_percent:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Daily loss circuit breaker triggered ({loss_pct:.2f}% >= {settings.max_daily_loss_percent:.2f}% limit).",
                400,
            )

    # 9. Live broker quote & slippage check
    try:
        quote: BrokerQuote = broker.get_quote(req.symbol)
    except BrokerError as exc:
        _record_rejection(db, req, broker.name, account_mode, str(exc), 502)
        raise  # unreachable

    live_exec_price = quote.ask if req.side == "BUY" else quote.bid
    if req.order_type == "market" and live_exec_price > 0:
        slippage_pct = abs(live_exec_price - req.entry_price) / live_exec_price * 100.0
        if slippage_pct > settings.max_execution_slippage_pct:
            _record_rejection(
                db,
                req,
                broker.name,
                account_mode,
                f"Live quote ({live_exec_price}) drifted {slippage_pct:.2f}% from planned entry ({req.entry_price}), exceeding {settings.max_execution_slippage_pct:.2f}% max slippage.",
                400,
            )

    # Submit to broker
    try:
        ticket, executed_price = broker.place_order(req, quote)
    except BrokerError as exc:
        _record_rejection(db, req, broker.name, account_mode, str(exc), 502)
        raise  # unreachable

    row = ExecutionOrder(
        analysis_id=req.analysis_id,
        idempotency_key=req.idempotency_key,
        broker_name=broker.name,
        account_mode=account_mode,
        symbol=req.symbol.upper().strip(),
        side=req.side,
        order_type=req.order_type,
        volume=req.volume,
        requested_price=req.entry_price,
        executed_price=executed_price,
        stop_loss=req.stop_loss,
        take_profit=req.take_profit,
        ticket=ticket,
        status="FILLED",
        error_message="",
        confirmed_by_user=True,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return serialize_order(row)
