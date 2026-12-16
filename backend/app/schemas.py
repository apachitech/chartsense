"""Pydantic schemas for LLM output, market context, validation guardrails, sizing, and MT5 broker."""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

AssetType = Literal["forex", "crypto", "stocks", "indices", "commodities"]
SignalType = Literal["BUY", "SELL", "WAIT"]
TrendType = Literal["uptrend", "downtrend", "range"]
EntryType = Literal["market", "limit_retest", "breakout"]
StopMethodType = Literal["structure", "atr", "both"]
OutcomeType = Literal["PENDING", "WIN", "LOSS", "BREAKEVEN", "SKIPPED"]
BrokerAccountMode = Literal["DEMO", "LIVE", "SIMULATED", "DISCONNECTED"]


class KeyLevels(BaseModel):
    support: list[float] = Field(default_factory=list)
    resistance: list[float] = Field(default_factory=list)


class PipsInfo(BaseModel):
    stop: float
    tp1: float


class GeminiIndicatorItem(BaseModel):
    name: str
    value: str


class NewsEvent(BaseModel):
    title: str
    currency: str
    impact: str
    event_time: str
    minutes_until: int


class MarketContextData(BaseModel):
    symbol: str
    asset_type: AssetType
    timeframe: str
    source: str
    live_price: float | None = None
    bid: float | None = None
    ask: float | None = None
    spread_pips: float | None = None
    atr_14: float | None = None
    ema_20: float | None = None
    session_high: float | None = None
    session_low: float | None = None
    volatility_pct: float | None = None
    funding_rate: float | None = None
    upcoming_news: list[NewsEvent] = Field(default_factory=list)
    high_impact_imminent: bool = False
    fetched_at: str = ""
    error: str | None = None


class RawTradePlan(BaseModel):
    chart_readable: bool = True
    signal: SignalType
    confidence: int = Field(ge=0, le=100)
    trend: TrendType
    current_price: float | None = None
    entry: float | None = None
    entry_type: EntryType | None = None
    stop_loss: float | None = None
    stop_method: StopMethodType | None = None
    take_profit: list[float] = Field(default_factory=list)
    risk_reward: float | None = None
    pips: PipsInfo | None = None
    key_levels: KeyLevels = Field(default_factory=KeyLevels)
    patterns_detected: list[str] = Field(default_factory=list)
    indicators_read: dict[str, str | float | int | bool] = Field(default_factory=dict)
    reasoning: str
    invalidation: str
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def normalize_legacy_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        normalized = dict(data)
        if "chart_readable" not in normalized and "price_axis_readable" in normalized:
            normalized["chart_readable"] = normalized["price_axis_readable"]

        raw_signal = normalized.get("signal")
        if isinstance(raw_signal, str):
            sig = raw_signal.strip().upper()
            if sig in ("BUY", "LONG"):
                normalized["signal"] = "BUY"
            elif sig in ("SELL", "SHORT"):
                normalized["signal"] = "SELL"
            elif sig in ("WAIT", "HOLD", "NEUTRAL", "NO_TRADE", "NO TRADE", "NONE"):
                normalized["signal"] = "WAIT"
            else:
                normalized["signal"] = sig

        raw_trend = normalized.get("trend")
        if isinstance(raw_trend, str):
            tr = raw_trend.strip().lower()
            if tr in ("sideways", "ranging", "consolidation"):
                normalized["trend"] = "range"
            else:
                normalized["trend"] = tr

        if normalized.get("take_profit") is None:
            normalized["take_profit"] = []

        sm = normalized.get("stop_method")
        if sm == "structure_and_atr":
            normalized["stop_method"] = "both"
        elif sm in ("none", ""):
            normalized["stop_method"] = None

        if normalized.get("entry_type") == "":
            normalized["entry_type"] = None

        return normalized

    @field_validator("indicators_read", mode="before")
    @classmethod
    def normalize_indicators(cls, value: Any) -> dict[str, str | float | int | bool]:
        if value is None:
            return {}
        if isinstance(value, dict):
            return value
        if isinstance(value, list):
            result: dict[str, str | float | int | bool] = {}
            for item in value:
                if isinstance(item, dict) and "name" in item and "value" in item:
                    name = str(item["name"]).strip()
                    if name:
                        result[name] = item["value"]
            return result
        return {}


class GeminiTradePlanWire(BaseModel):
    """Gemini-compatible 18-field schema avoiding dict/additionalProperties limitations."""

    chart_readable: bool = True
    signal: SignalType
    confidence: int = Field(ge=0, le=100)
    trend: TrendType
    current_price: float | None = None
    entry: float | None = None
    entry_type: EntryType | None = None
    stop_loss: float | None = None
    stop_method: StopMethodType | None = None
    take_profit: list[float] = Field(default_factory=list)
    risk_reward: float | None = None
    pips: PipsInfo | None = None
    key_levels: KeyLevels = Field(default_factory=KeyLevels)
    patterns_detected: list[str] = Field(default_factory=list)
    indicators_read: list[GeminiIndicatorItem] = Field(default_factory=list)
    reasoning: str
    invalidation: str
    warnings: list[str] = Field(default_factory=list)


class ValidatedTradePlan(RawTradePlan):
    original_signal: SignalType
    guardrail_triggered: bool = False
    validation_errors: list[str] = Field(default_factory=list)


class PositionSizingResult(BaseModel):
    asset_type: AssetType
    symbol: str
    account_size: float
    risk_percent: float
    risk_amount: float
    position_size: float | None = None
    whole_units: int | None = None
    unit_label: str
    notional_value: float | None = None
    stop_distance_price: float | None = None
    stop_distance_percent: float | None = None
    tp_distances_price: list[float] = Field(default_factory=list)

    # Forex-specific fields
    pip_size: float | None = None
    stop_distance_pips: float | None = None
    tp_distances_pips: list[float] = Field(default_factory=list)
    pip_value_per_standard_lot: float | None = None
    forex_lots: float | None = None

    notes: list[str] = Field(default_factory=list)


class AnalysisImageOut(BaseModel):
    id: int
    timeframe: str
    url: str
    mime_type: str
    sort_order: int


class AnalysisResponse(BaseModel):
    id: int
    created_at: datetime
    asset_type: AssetType
    symbol: str
    primary_timeframe: str
    timeframes: list[str]
    account_size: float
    risk_percent: float
    min_rr: float
    provider_name: str
    plan: ValidatedTradePlan
    sizing: PositionSizingResult
    market_context: MarketContextData | None = None
    images: list[AnalysisImageOut]
    outcome: OutcomeType
    actual_exit_price: float | None = None
    actual_r: float | None = None
    outcome_notes: str = ""
    disclaimer: str


class OutcomeUpdateRequest(BaseModel):
    outcome: OutcomeType
    actual_exit_price: float | None = None
    actual_r: float | None = None
    outcome_notes: str = ""


class JournalStats(BaseModel):
    total_analyses: int
    buy_count: int
    sell_count: int
    wait_count: int
    logged_outcomes: int
    wins: int
    losses: int
    breakeven: int
    skipped: int
    win_rate: float | None = None
    avg_actual_r: float | None = None


class SettingsResponse(BaseModel):
    vision_provider: str
    gemini_model: str
    has_api_key: bool
    api_key_masked: str
    default_risk_percent: float
    default_min_rr: float
    default_timeframe: str
    default_account_size: float
    enable_market_context: bool = True
    broker_provider: str = "simulated"
    mt5_allow_live: bool = False


class SettingsUpdateRequest(BaseModel):
    vision_provider: Literal["gemini", "mock"] | None = None
    gemini_model: str | None = None
    gemini_api_key: str | None = None
    clear_api_key: bool = False
    default_risk_percent: float | None = Field(default=None, gt=0, le=25)
    default_min_rr: float | None = Field(default=None, ge=0.5, le=10)
    default_timeframe: str | None = None
    default_account_size: float | None = Field(default=None, gt=0)
    enable_market_context: bool | None = None
    broker_provider: Literal["mt5", "simulated"] | None = None


class BrokerStatus(BaseModel):
    broker_name: str
    connected: bool
    account_mode: BrokerAccountMode
    login: int | None = None
    server: str = ""
    currency: str = "USD"
    balance: float = 0.0
    equity: float = 0.0
    margin_free: float = 0.0
    daily_pnl: float = 0.0
    open_positions_count: int = 0
    live_execution_enabled: bool = False
    error: str | None = None


class BrokerQuote(BaseModel):
    symbol: str
    broker_symbol: str
    bid: float
    ask: float
    spread_points: float
    digits: int
    volume_min: float = 0.01
    volume_max: float = 100.0
    volume_step: float = 0.01
    tick_size: float | None = None
    tick_value: float | None = None
    contract_size: float | None = None
    filling_mode: int | None = None


class BrokerPosition(BaseModel):
    ticket: int
    symbol: str
    side: Literal["BUY", "SELL"]
    volume: float
    open_price: float
    current_price: float
    stop_loss: float | None = None
    take_profit: float | None = None
    profit: float = 0.0
    comment: str = ""


class OrderExecuteRequest(BaseModel):
    analysis_id: int | None = None
    symbol: str
    asset_type: AssetType = "forex"
    side: SignalType
    order_type: Literal["market", "limit"] = "market"
    volume: float = Field(..., gt=0)
    entry_price: float = Field(..., gt=0)
    stop_loss: float = Field(..., gt=0)
    take_profit: float | None = Field(default=None, gt=0)
    risk_percent: float = Field(default=1.0, gt=0, le=25)
    confirmed_by_user: bool = False
    idempotency_key: str = Field(..., min_length=4, max_length=64)


class OrderAuditOut(BaseModel):
    id: int
    created_at: datetime
    analysis_id: int | None = None
    idempotency_key: str
    broker_name: str
    account_mode: str
    symbol: str
    side: str
    order_type: str
    volume: float
    requested_price: float
    executed_price: float | None = None
    stop_loss: float
    take_profit: float | None = None
    ticket: int | None = None
    status: str
    error_message: str = ""
    confirmed_by_user: bool
