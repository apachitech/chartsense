"""Unit tests for deterministic post-validation guardrails."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas import RawTradePlan
from app.services.validator import validate_trade_plan


def _base_plan(**overrides) -> RawTradePlan:
    data = {
        "chart_readable": True,
        "signal": "BUY",
        "confidence": 80,
        "trend": "uptrend",
        "current_price": 1.0852,
        "entry": 1.0850,
        "entry_type": "market",
        "stop_loss": 1.0820,
        "stop_method": "structure",
        "take_profit": [1.0910, 1.0940],
        "risk_reward": 2.0,
        "pips": {"stop": 30.0, "tp1": 60.0},
        "key_levels": {"support": [1.0820], "resistance": [1.0910]},
        "patterns_detected": ["Pullback"],
        "indicators_read": {"EMA 20": "1.0842"},
        "reasoning": "Structure-based stop below swing low.",
        "invalidation": "Close below 1.0820.",
        "warnings": [],
    }
    data.update(overrides)
    return RawTradePlan.model_validate(data)


def test_valid_buy_passes_and_recomputes_rr_and_pips() -> None:
    raw = _base_plan(risk_reward=99.0, pips=None)
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "BUY"
    assert validated.guardrail_triggered is False
    assert validated.risk_reward == 2.0
    assert validated.pips is not None
    assert validated.pips.stop == 30.0
    assert validated.pips.tp1 == 60.0


def test_valid_sell_passes_with_none_pips_for_crypto() -> None:
    raw = _base_plan(
        signal="SELL",
        trend="downtrend",
        current_price=63950.0,
        entry=64000.0,
        entry_type="limit_retest",
        stop_loss=65000.0,
        stop_method="both",
        take_profit=[62000.0, 60500.0],
        risk_reward=1.0,
        pips={"stop": 100.0, "tp1": 200.0},  # should be cleared for non-forex
    )
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="crypto", symbol="BTCUSDT")
    assert validated.signal == "SELL"
    assert validated.guardrail_triggered is False
    assert validated.risk_reward == 2.0
    assert validated.pips is None


def test_invalid_buy_stop_above_entry_downgrades_and_nulls_trade_fields() -> None:
    raw = _base_plan(signal="BUY", entry=1.0850, stop_loss=1.0880, take_profit=[1.0910])
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "WAIT"
    assert validated.original_signal == "BUY"
    assert validated.guardrail_triggered is True
    assert validated.entry is None
    assert validated.entry_type is None
    assert validated.stop_loss is None
    assert validated.stop_method is None
    assert validated.take_profit == []
    assert validated.risk_reward is None
    assert validated.pips is None
    assert any("Invalid BUY levels" in err for err in validated.validation_errors)


def test_invalid_buy_non_ascending_tps_downgrades_to_wait() -> None:
    raw = _base_plan(signal="BUY", entry=1.0850, stop_loss=1.0820, take_profit=[1.0940, 1.0910])
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True
    assert any("ascending" in err.lower() for err in validated.validation_errors)


def test_invalid_sell_stop_below_entry_downgrades_to_wait() -> None:
    raw = _base_plan(
        signal="SELL",
        trend="downtrend",
        entry=100.0,
        stop_loss=98.0,
        take_profit=[95.0, 92.0],
    )
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="stocks", symbol="AAPL")
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True
    assert any("Invalid SELL levels" in err for err in validated.validation_errors)


def test_invalid_sell_non_descending_tps_downgrades_to_wait() -> None:
    raw = _base_plan(
        signal="SELL",
        trend="downtrend",
        entry=100.0,
        stop_loss=103.0,
        take_profit=[94.0, 96.0],
    )
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="stocks", symbol="AAPL")
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True


def test_zero_stop_distance_downgrades_to_wait() -> None:
    raw = _base_plan(signal="BUY", entry=1.0850, stop_loss=1.0850, take_profit=[1.0910])
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True


def test_low_risk_reward_downgrades_to_wait() -> None:
    raw = _base_plan(
        signal="BUY",
        entry=1.0850,
        stop_loss=1.0810,
        take_profit=[1.0895, 1.0930],
        risk_reward=2.5,
    )
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "WAIT"
    assert validated.guardrail_triggered is True
    assert validated.risk_reward is None
    assert any("below minimum" in w.lower() for w in validated.warnings)


def test_unreadable_chart_forces_wait() -> None:
    raw = _base_plan(signal="BUY", chart_readable=False)
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "WAIT"
    assert validated.chart_readable is False
    assert validated.guardrail_triggered is True
    assert validated.entry is None
    assert any("axis" in w.lower() for w in validated.warnings)


def test_crypto_tight_stop_emits_warning() -> None:
    raw = _base_plan(
        signal="BUY",
        entry=60000.0,
        stop_loss=59880.0,
        take_profit=[60300.0, 60600.0],
    )
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="crypto", symbol="BTCUSDT")
    assert validated.signal == "BUY"
    assert any("crypto" in w.lower() and "tight" in w.lower() for w in validated.warnings)


def test_low_confidence_adds_warning() -> None:
    raw = _base_plan(signal="BUY", confidence=42)
    validated = validate_trade_plan(raw, min_rr=1.5, asset_type="forex", symbol="EURUSD")
    assert validated.signal == "BUY"
    assert any("confidence" in w.lower() for w in validated.warnings)


def test_indicators_list_and_legacy_stop_method_normalization() -> None:
    raw = _base_plan(
        stop_method="structure_and_atr",
        indicators_read=[
            {"name": "EMA 20", "value": "1.0842"},
            {"name": "RSI(14)", "value": "58.2"},
        ],
    )
    assert raw.stop_method == "both"
    assert raw.indicators_read == {"EMA 20": "1.0842", "RSI(14)": "58.2"}


def test_signal_and_trend_normalization() -> None:
    buy = _base_plan(signal="buy", trend="uptrend")
    assert buy.signal == "BUY"

    sell = _base_plan(
        signal=" short ",
        trend="DOWNTREND",
        entry=100.0,
        stop_loss=102.0,
        take_profit=[96.0],
    )
    assert sell.signal == "SELL"
    assert sell.trend == "downtrend"

    wait = _base_plan(signal="hold", trend="sideways", take_profit=None)
    assert wait.signal == "WAIT"
    assert wait.trend == "range"
    assert wait.take_profit == []
