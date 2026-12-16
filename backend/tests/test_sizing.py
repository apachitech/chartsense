"""Unit tests for asset-aware position sizing calculations."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.sizing import calculate_position_sizing


def test_forex_usd_quote_pips_and_lots() -> None:
    # Account $10,000, risk 1% = $100 risk.
    # Entry 1.0850, SL 1.0820 => 30 pips. Pip value = $10/lot => 100 / (30 * 10) = 0.333 lots
    res = calculate_position_sizing(
        asset_type="forex",
        symbol="EURUSD",
        account_size=10000.0,
        risk_percent=1.0,
        entry=1.0850,
        stop_loss=1.0820,
        take_profit=[1.0910, 1.0940],
    )
    assert res.risk_amount == 100.0
    assert res.pip_size == 0.0001
    assert res.stop_distance_pips == 30.0
    assert res.tp_distances_pips == [60.0, 90.0]
    assert res.pip_value_per_standard_lot == 10.0
    assert res.forex_lots == 0.333
    assert res.unit_label == "lots"


def test_forex_jpy_pair_pip_size_and_lots() -> None:
    # USDJPY: entry 150.00, SL 149.50 => 50 pips (0.01 pip size).
    # Pip value per std lot = (100,000 * 0.01) / 150.00 = 6.6667
    res = calculate_position_sizing(
        asset_type="forex",
        symbol="USDJPY",
        account_size=10000.0,
        risk_percent=1.0,
        entry=150.00,
        stop_loss=149.50,
        take_profit=[151.00],
    )
    assert res.pip_size == 0.01
    assert res.stop_distance_pips == 50.0
    assert res.tp_distances_pips == [100.0]
    assert abs((res.pip_value_per_standard_lot or 0) - 6.6667) < 0.001
    # 100 / (50 * 6.6667) = 0.30 lots
    assert res.forex_lots == 0.3


def test_crypto_coin_sizing_and_leverage_warning() -> None:
    # Account $10,000, risk 2% = $200 risk. Entry 64,000, SL 63,500 (dist 500) => 0.4 BTC ($25,600 notional > $10k)
    res = calculate_position_sizing(
        asset_type="crypto",
        symbol="BTCUSDT",
        account_size=10000.0,
        risk_percent=2.0,
        entry=64000.0,
        stop_loss=63500.0,
        take_profit=[66000.0],
    )
    assert res.risk_amount == 200.0
    assert res.position_size == 0.4
    assert res.unit_label == "coins"
    assert res.notional_value == 25600.0
    assert any("exceeds account size" in n.lower() for n in res.notes)


def test_stocks_whole_shares() -> None:
    # Account $25,000, risk 1% = $250 risk. Entry 224.50, SL 220.50 (dist 4.0) => 62.5 -> 62 whole shares
    res = calculate_position_sizing(
        asset_type="stocks",
        symbol="AAPL",
        account_size=25000.0,
        risk_percent=1.0,
        entry=224.50,
        stop_loss=220.50,
        take_profit=[232.50],
    )
    assert res.risk_amount == 250.0
    assert res.position_size == 62.5
    assert res.whole_units == 62
    assert res.unit_label == "shares"


def test_indices_contracts() -> None:
    # Account $50,000, risk 1% = $500. Entry 20450, SL 20310 (dist 140) => 3.5714 -> 3 whole contracts
    res = calculate_position_sizing(
        asset_type="indices",
        symbol="US100",
        account_size=50000.0,
        risk_percent=1.0,
        entry=20450.0,
        stop_loss=20310.0,
        take_profit=[20730.0],
    )
    assert res.whole_units == 3
    assert res.unit_label == "contracts"


def test_missing_levels_returns_na_safely() -> None:
    res = calculate_position_sizing(
        asset_type="forex",
        symbol="EURUSD",
        account_size=10000.0,
        risk_percent=1.0,
        entry=None,
        stop_loss=None,
        take_profit=[],
    )
    assert res.position_size is None
    assert res.risk_amount == 100.0
    assert res.notes
