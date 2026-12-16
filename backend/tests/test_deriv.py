"""Tests for Deriv MT5 support: aliases, tick sizing, Boom/Crash warnings, MT5 OHLCV, and FOK/IOC."""

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.brokers.base import BrokerAdapter
from app.brokers.mt5_adapter import MT5BrokerAdapter
from app.schemas import BrokerPosition, BrokerQuote, BrokerStatus, OrderExecuteRequest, RawTradePlan
from app.services.deriv import expand_deriv_alias, is_boom_or_crash, is_deriv_synthetic
from app.services.market_context import fetch_market_context
from app.services.sizing import calculate_position_sizing
from app.services.validator import validate_trade_plan


def test_deriv_symbol_detection_and_aliases() -> None:
    assert is_deriv_synthetic("Volatility 75 Index") is True
    assert is_deriv_synthetic("v75") is True
    assert is_deriv_synthetic("Boom 1000 Index") is True
    assert is_deriv_synthetic("Step Index") is True
    assert is_deriv_synthetic("EURUSD") is False
    assert is_boom_or_crash("Boom 1000 Index") is True
    assert is_boom_or_crash("Crash 500 Index") is True
    assert is_boom_or_crash("Volatility 75 Index") is False
    assert "Volatility 75 Index" in expand_deriv_alias("v75")


def test_deriv_tick_sizing_and_min_lot_warning() -> None:
    # V75: tick_size=0.01, tick_value=$0.01 => $1 per 1.00 price move per 1.0 lot.
    # Risk $100, stop dist = 500 => ticks=50000 => 100 / (50000 * 0.01) = 0.20 lots.
    quote = BrokerQuote(
        symbol="Volatility 75 Index",
        broker_symbol="Volatility 75 Index",
        bid=118200.0,
        ask=118245.0,
        spread_points=4500.0,
        digits=2,
        volume_min=0.001,
        volume_max=50.0,
        volume_step=0.001,
        tick_size=0.01,
        tick_value=0.01,
    )
    res = calculate_position_sizing(
        asset_type="indices",
        symbol="Volatility 75 Index",
        account_size=10000.0,
        risk_percent=1.0,
        entry=118200.0,
        stop_loss=117700.0,
        take_profit=[119200.0],
        broker_quote=quote,
    )
    assert res.unit_label == "lots"
    assert res.position_size == 0.2
    assert res.forex_lots == 0.2
    assert any("tick_value" in n for n in res.notes)

    # Boom 1000: min lot = 0.20; tiny risk ($5) with stop dist 100 => 0.05 lots (< 0.20 min lot)
    boom_quote = BrokerQuote(
        symbol="Boom 1000 Index",
        broker_symbol="Boom 1000 Index",
        bid=14250.0,
        ask=14251.0,
        spread_points=100.0,
        digits=2,
        volume_min=0.2,
        volume_max=50.0,
        volume_step=0.01,
        tick_size=0.01,
        tick_value=0.01,
    )
    small_res = calculate_position_sizing(
        asset_type="indices",
        symbol="Boom 1000 Index",
        account_size=500.0,
        risk_percent=1.0,
        entry=14250.0,
        stop_loss=14150.0,
        take_profit=[14450.0],
        broker_quote=boom_quote,
    )
    assert small_res.position_size == 0.05
    assert any("below broker minimum" in n.lower() for n in small_res.notes)


def test_boom_crash_emits_spike_slippage_warning() -> None:
    raw = RawTradePlan.model_validate(
        {
            "chart_readable": True,
            "signal": "SELL",
            "confidence": 75,
            "trend": "downtrend",
            "current_price": 14250.0,
            "entry": 14250.0,
            "entry_type": "market",
            "stop_loss": 14350.0,
            "stop_method": "structure",
            "take_profit": [14000.0],
            "risk_reward": 2.5,
            "key_levels": {"support": [14000.0], "resistance": [14340.0]},
            "patterns_detected": [],
            "indicators_read": {},
            "reasoning": "Downtrend below resistance.",
            "invalidation": "Break above 14350.",
            "warnings": [],
        }
    )
    validated = validate_trade_plan(
        raw, min_rr=1.5, asset_type="indices", symbol="Boom 1000 Index"
    )
    assert validated.signal == "SELL"
    assert any("spike slippage" in w.lower() for w in validated.warnings)


def test_mt5_case_insensitive_deriv_resolver_and_filling_mode() -> None:
    v75_info = SimpleNamespace(
        name="Volatility 75 Index",
        visible=True,
        digits=2,
        point=0.01,
        volume_min=0.001,
        volume_max=50.0,
        volume_step=0.001,
        trade_tick_size=0.01,
        trade_tick_value=0.01,
        trade_contract_size=1.0,
        filling_mode=1,  # FOK bitmask
    )

    fake_mt5 = SimpleNamespace(
        ORDER_FILLING_FOK=0,
        ORDER_FILLING_IOC=1,
        ORDER_FILLING_RETURN=2,
        symbol_info=lambda name: v75_info if name == "Volatility 75 Index" else None,
        symbols_get=lambda: [v75_info],
        symbol_select=lambda _n, _v: True,
    )

    adapter = MT5BrokerAdapter()
    resolved_name, resolved_info = adapter._resolve_symbol(fake_mt5, "volatility 75 index")
    assert resolved_name == "Volatility 75 Index"
    assert adapter._resolve_filling_mode(fake_mt5, resolved_info) == 0  # FOK

    # Alias shorthand 'v75' also resolves
    alias_name, _ = adapter._resolve_symbol(fake_mt5, "v75")
    assert alias_name == "Volatility 75 Index"


def test_mt5_native_ohlcv_used_for_synthetic_market_context() -> None:
    class FakeDerivMT5(BrokerAdapter):
        name = "mt5"

        def get_status(self) -> BrokerStatus:
            return BrokerStatus(
                broker_name="mt5",
                connected=True,
                account_mode="DEMO",
                server="Deriv-Demo",
                balance=10000.0,
            )

        def get_quote(self, symbol: str) -> BrokerQuote:
            return BrokerQuote(
                symbol=symbol,
                broker_symbol="Volatility 75 Index",
                bid=118200.0,
                ask=118245.0,
                spread_points=4500.0,
                digits=2,
            )

        def get_ohlcv(self, symbol: str, timeframe: str, count: int = 60):
            highs = [118000.0 + i * 25.0 for i in range(30)]
            lows = [117800.0 + i * 25.0 for i in range(30)]
            closes = [117900.0 + i * 25.0 for i in range(30)]
            return highs, lows, closes

        def get_positions(self) -> list[BrokerPosition]:
            return []

        def place_order(self, req: OrderExecuteRequest, quote: BrokerQuote):
            return 1, quote.ask

        def close_position(self, ticket: int) -> dict:
            return {"closed": True}

    ctx = asyncio.run(
        fetch_market_context("indices", "Volatility 75 Index", "1H", broker=FakeDerivMT5())
    )
    assert "mt5:Volatility 75 Index" in ctx.source
    assert "mt5-bars:Volatility 75 Index" in ctx.source
    assert ctx.atr_14 is not None and ctx.atr_14 > 0
    assert ctx.ema_20 is not None
    assert ctx.upcoming_news == []
    assert ctx.high_impact_imminent is False
