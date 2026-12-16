"""Asset-aware paper-trading position sizing calculations (with MT5/Deriv contract spec support)."""

import math

from app.schemas import AssetType, BrokerQuote, PositionSizingResult
from app.services.deriv import is_deriv_synthetic


def _clean_symbol(symbol: str) -> str:
    return "".join(ch for ch in symbol.upper() if ch.isalnum())


def calculate_position_sizing(
    asset_type: AssetType,
    symbol: str,
    account_size: float,
    risk_percent: float,
    entry: float | None,
    stop_loss: float | None,
    take_profit: list[float],
    broker_quote: BrokerQuote | None = None,
) -> PositionSizingResult:
    """Compute asset-aware position sizing from (account_size * risk%) / |entry - stop_loss|."""
    risk_amount = round(account_size * (risk_percent / 100.0), 2)
    display_symbol = (
        symbol.strip() if is_deriv_synthetic(symbol) else symbol.upper().strip()
    )
    unit_labels: dict[AssetType, str] = {
        "forex": "lots",
        "crypto": "coins",
        "stocks": "shares",
        "indices": "contracts",
        "commodities": "units",
    }
    unit_label = "lots" if is_deriv_synthetic(symbol) else unit_labels[asset_type]

    if (
        entry is None
        or stop_loss is None
        or not math.isfinite(entry)
        or not math.isfinite(stop_loss)
        or entry <= 0
        or stop_loss <= 0
        or entry == stop_loss
    ):
        return PositionSizingResult(
            asset_type=asset_type,
            symbol=display_symbol,
            account_size=account_size,
            risk_percent=risk_percent,
            risk_amount=risk_amount,
            unit_label=unit_label,
            notes=[
                "Position size unavailable until valid entry and stop_loss levels are established."
            ],
        )

    stop_dist = abs(entry - stop_loss)
    stop_pct = round((stop_dist / entry) * 100.0, 3)
    tp_dists = [round(abs(tp - entry), 6) for tp in take_profit if math.isfinite(tp)]
    notes: list[str] = []

    # Broker tick_value/tick_size sizing for Deriv Synthetic Indices or MT5 Indices/Commodities
    if (
        broker_quote is not None
        and broker_quote.tick_size is not None
        and broker_quote.tick_value is not None
        and broker_quote.tick_size > 0
        and broker_quote.tick_value > 0
        and (is_deriv_synthetic(symbol) or asset_type in ("indices", "commodities"))
    ):
        ticks = stop_dist / broker_quote.tick_size
        raw_lots = risk_amount / (ticks * broker_quote.tick_value)
        step = broker_quote.volume_step if broker_quote.volume_step > 0 else 0.01
        stepped_lots = round(math.floor(raw_lots / step) * step, 6)
        if raw_lots < broker_quote.volume_min:
            notes.append(
                f"Calculated size ({raw_lots:.4f} lots) is below broker minimum ({broker_quote.volume_min} lots); "
                f"taking {broker_quote.volume_min} lots will risk more than {risk_percent}%."
            )
        notes.append(
            f"Sized using MT5 contract specs ({broker_quote.broker_symbol}: "
            f"tick_size={broker_quote.tick_size}, tick_value=${broker_quote.tick_value}, "
            f"step={step})."
        )
        return PositionSizingResult(
            asset_type=asset_type,
            symbol=display_symbol,
            account_size=account_size,
            risk_percent=risk_percent,
            risk_amount=risk_amount,
            position_size=round(raw_lots, 4),
            unit_label="lots",
            notional_value=round(stepped_lots * entry, 2),
            stop_distance_price=round(stop_dist, 6),
            stop_distance_percent=stop_pct,
            tp_distances_price=tp_dists,
            forex_lots=stepped_lots,
            notes=notes,
        )

    if asset_type == "forex":
        sym = _clean_symbol(symbol)
        is_jpy = "JPY" in sym
        pip_size = 0.01 if is_jpy else 0.0001
        stop_pips = round(stop_dist / pip_size, 2)
        tp_pips = [round(d / pip_size, 2) for d in tp_dists]

        if sym.endswith("USD"):
            pip_value_std_lot = 100_000.0 * pip_size
        elif sym.startswith("USD"):
            pip_value_std_lot = (100_000.0 * pip_size) / entry
        elif is_jpy:
            pip_value_std_lot = (100_000.0 * pip_size) / entry
            notes.append(
                "Cross-JPY pip value estimated in USD from pair price; confirm live quote rate."
            )
        else:
            pip_value_std_lot = 100_000.0 * pip_size
            notes.append(
                "Cross-pair pip value approximated at $10/pip per standard lot; verify quote conversion."
            )

        lots = risk_amount / (stop_pips * pip_value_std_lot)
        units = lots * 100_000.0
        notional = round(units * entry, 2) if sym.endswith("USD") else round(units, 2)

        return PositionSizingResult(
            asset_type=asset_type,
            symbol=display_symbol,
            account_size=account_size,
            risk_percent=risk_percent,
            risk_amount=risk_amount,
            position_size=round(lots, 3),
            whole_units=int(round(units)),
            unit_label="lots",
            notional_value=notional,
            stop_distance_price=round(stop_dist, 6),
            stop_distance_percent=stop_pct,
            tp_distances_price=tp_dists,
            pip_size=pip_size,
            stop_distance_pips=stop_pips,
            tp_distances_pips=tp_pips,
            pip_value_per_standard_lot=round(pip_value_std_lot, 4),
            forex_lots=round(lots, 3),
            notes=notes,
        )

    raw_size = risk_amount / stop_dist

    if asset_type == "crypto":
        notional = round(raw_size * entry, 2)
        if notional > account_size:
            notes.append(
                f"Notional position (${notional:,.2f}) exceeds account size (${account_size:,.2f}), "
                "which implies leverage or requires reducing risk %."
            )
        return PositionSizingResult(
            asset_type=asset_type,
            symbol=display_symbol,
            account_size=account_size,
            risk_percent=risk_percent,
            risk_amount=risk_amount,
            position_size=round(raw_size, 6),
            unit_label="coins",
            notional_value=notional,
            stop_distance_price=round(stop_dist, 6),
            stop_distance_percent=stop_pct,
            tp_distances_price=tp_dists,
            notes=notes,
        )

    if asset_type == "stocks":
        whole_shares = math.floor(raw_size)
        notional = round(whole_shares * entry, 2)
        if whole_shares == 0:
            notes.append(
                "Risk amount is smaller than 1 share stop distance; 0 whole shares allowed within risk budget."
            )
        if notional > account_size:
            notes.append(
                f"Share cost (${notional:,.2f}) exceeds cash account size (${account_size:,.2f})."
            )
        return PositionSizingResult(
            asset_type=asset_type,
            symbol=display_symbol,
            account_size=account_size,
            risk_percent=risk_percent,
            risk_amount=risk_amount,
            position_size=round(raw_size, 4),
            whole_units=whole_shares,
            unit_label="shares",
            notional_value=notional,
            stop_distance_price=round(stop_dist, 6),
            stop_distance_percent=stop_pct,
            tp_distances_price=tp_dists,
            notes=notes,
        )

    whole_contracts = math.floor(raw_size)
    notional = round(raw_size * entry, 2)
    return PositionSizingResult(
        asset_type=asset_type,
        symbol=display_symbol,
        account_size=account_size,
        risk_percent=risk_percent,
        risk_amount=risk_amount,
        position_size=round(raw_size, 4),
        whole_units=whole_contracts,
        unit_label=unit_label,
        notional_value=notional,
        stop_distance_price=round(stop_dist, 6),
        stop_distance_percent=stop_pct,
        tp_distances_price=tp_dists,
        notes=notes,
    )
