"""Unit tests for Live Market Context helpers and price-deviation/news guardrails."""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas import RawTradePlan
from app.services.market_context import (
    compute_atr_14,
    compute_ema,
    filter_relevant_news,
    map_symbol_to_binance,
    map_symbol_to_yahoo,
)
from app.services.validator import validate_trade_plan


def test_symbol_mappers_cover_all_5_asset_classes() -> None:
    assert map_symbol_to_yahoo("forex", "EURUSD") == "EURUSD=X"
    assert map_symbol_to_yahoo("crypto", "BTCUSDT") == "BTC-USD"
    assert map_symbol_to_yahoo("stocks", "AAPL") == "AAPL"
    assert map_symbol_to_yahoo("indices", "US100") == "^NDX"
    assert map_symbol_to_yahoo("commodities", "XAUUSD") == "GC=F"
    assert map_symbol_to_binance("BTCUSD") == "BTCUSDT"
    assert map_symbol_to_binance("ETHUSDT") == "ETHUSDT"


def test_compute_atr_14_and_ema_20() -> None:
    highs = [101.0 + i * 0.5 for i in range(25)]
    lows = [99.0 + i * 0.5 for i in range(25)]
    closes = [100.0 + i * 0.5 for i in range(25)]
    atr = compute_atr_14(highs, lows, closes)
    ema = compute_ema(closes, 20)
    assert atr is not None and atr > 0
    assert ema is not None and 100.0 < ema < closes[-1]


def test_filter_relevant_news_detects_imminent_high_impact() -> None:
    now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    events = [
        {
            "title": "US CPI m/m",
            "country": "USD",
            "impact": "High",
            "date": (now + timedelta(minutes=25)).isoformat(),
        },
        {
            "title": "JPY Tertiary Activity",
            "country": "JPY",
            "impact": "Low",
            "date": (now + timedelta(minutes=10)).isoformat(),
        },
        {
            "title": "EUR ECB Speech",
            "country": "EUR",
            "impact": "Medium",
            "date": (now + timedelta(hours=3)).isoformat(),
        },
    ]
    upcoming, imminent = filter_relevant_news(events, "forex", "EURUSD", now_utc=now)
    assert imminent is True
    assert len(upcoming) == 2
    assert upcoming[0].title == "US CPI m/m"


def test_live_price_deviation_downgrades_to_wait() -> None:
    raw = RawTradePlan.model_validate(
        {
            "chart_readable": True,
            "signal": "BUY",
            "confidence": 82,
            "trend": "uptrend",
            "current_price": 1.0850,
            "entry": 1.0850,
            "entry_type": "market",
            "stop_loss": 1.0820,
            "stop_method": "structure",
            "take_profit": [1.0910, 1.0940],
            "risk_reward": 2.0,
            "key_levels": {"support": [1.0820], "resistance": [1.0910]},
            "patterns_detected": [],
            "indicators_read": {},
            "reasoning": "Bullish pullback.",
            "invalidation": "Close below 1.0820.",
            "warnings": [],
        }
    )
    # Live price is 1.1500 (>5% off from 1.0850) -> forces WAIT
    validated = validate_trade_plan(
        raw,
        min_rr=1.5,
        asset_type="forex",
        symbol="EURUSD",
        live_price=1.1500,
        max_price_deviation_pct=3.0,
        high_impact_imminent=True,
    )
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True
    assert any("deviates" in w.lower() for w in validated.warnings)
    assert any("high-impact" in w.lower() for w in validated.warnings)
