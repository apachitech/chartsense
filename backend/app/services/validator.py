"""Deterministic post-validation guardrails for LLM trade plans."""

import math

from app.schemas import AssetType, PipsInfo, RawTradePlan, ValidatedTradePlan
from app.services.deriv import is_boom_or_crash


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        cleaned = item.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            result.append(cleaned)
    return result


def _is_finite_positive(value: float | None) -> bool:
    return value is not None and math.isfinite(value) and value > 0


def validate_trade_plan(
    raw: RawTradePlan,
    min_rr: float = 1.5,
    asset_type: AssetType = "forex",
    symbol: str = "",
    live_price: float | None = None,
    max_price_deviation_pct: float = 3.0,
    high_impact_imminent: bool = False,
) -> ValidatedTradePlan:
    """Validate and enforce deterministic safety/math guardrails on raw model output."""
    original_signal = raw.signal
    signal = raw.signal
    warnings = list(raw.warnings)
    validation_errors: list[str] = []
    guardrail_triggered = False

    entry = raw.entry
    entry_type = raw.entry_type
    stop_loss = raw.stop_loss
    stop_method = raw.stop_method
    take_profit = list(raw.take_profit)
    recomputed_rr: float | None = None
    pips: PipsInfo | None = None

    # 1. Chart & price-axis readability guardrail
    if not raw.chart_readable:
        msg = "Chart or price axis is unreadable or cropped; returning WAIT instead of guessing prices."
        if original_signal in ("BUY", "SELL"):
            signal = "WAIT"
            guardrail_triggered = True
            validation_errors.append(msg)
        if not any(
            k in w.lower()
            for w in warnings
            for k in ("axis", "cropped", "readable", "scale")
        ):
            warnings.append(msg)

    # 2. Directional side, numeric validity, and R:R validation for BUY / SELL
    if signal in ("BUY", "SELL"):
        if not _is_finite_positive(entry) or not _is_finite_positive(stop_loss):
            msg = "Missing or non-positive entry/stop_loss price; downgraded to WAIT."
            validation_errors.append(msg)
            warnings.append(msg)
            signal = "WAIT"
            guardrail_triggered = True
        elif not take_profit or not all(_is_finite_positive(tp) for tp in take_profit):
            msg = "Missing or invalid take_profit target(s); downgraded to WAIT."
            validation_errors.append(msg)
            warnings.append(msg)
            signal = "WAIT"
            guardrail_triggered = True
        elif entry == stop_loss:
            msg = "Entry equals stop_loss (zero risk distance); downgraded to WAIT."
            validation_errors.append(msg)
            warnings.append(msg)
            signal = "WAIT"
            guardrail_triggered = True
        else:
            assert entry is not None and stop_loss is not None
            tp1 = take_profit[0]

            if signal == "BUY":
                if not (stop_loss < entry < tp1):
                    msg = (
                        f"Invalid BUY levels (require stop_loss < entry < take_profit[0], "
                        f"got SL={stop_loss}, Entry={entry}, TP1={tp1}); downgraded to WAIT."
                    )
                    validation_errors.append(msg)
                    warnings.append(msg)
                    signal = "WAIT"
                    guardrail_triggered = True
                elif any(
                    take_profit[i] >= take_profit[i + 1]
                    for i in range(len(take_profit) - 1)
                ):
                    msg = "BUY take_profit targets must be strictly ascending; downgraded to WAIT."
                    validation_errors.append(msg)
                    warnings.append(msg)
                    signal = "WAIT"
                    guardrail_triggered = True

            elif signal == "SELL":
                if not (stop_loss > entry > tp1):
                    msg = (
                        f"Invalid SELL levels (require stop_loss > entry > take_profit[0], "
                        f"got SL={stop_loss}, Entry={entry}, TP1={tp1}); downgraded to WAIT."
                    )
                    validation_errors.append(msg)
                    warnings.append(msg)
                    signal = "WAIT"
                    guardrail_triggered = True
                elif any(
                    take_profit[i] <= take_profit[i + 1]
                    for i in range(len(take_profit) - 1)
                ):
                    msg = "SELL take_profit targets must be strictly descending; downgraded to WAIT."
                    validation_errors.append(msg)
                    warnings.append(msg)
                    signal = "WAIT"
                    guardrail_triggered = True

            # Recompute R:R deterministically if side checks passed
            if signal in ("BUY", "SELL"):
                risk_dist = abs(entry - stop_loss)
                reward_dist = abs(tp1 - entry)
                recomputed_rr = round(reward_dist / risk_dist, 2)

                if recomputed_rr < min_rr:
                    msg = (
                        f"Computed risk/reward 1:{recomputed_rr:.2f} is below minimum 1:{min_rr:.2f}; "
                        "downgraded to WAIT."
                    )
                    validation_errors.append(msg)
                    warnings.append(msg)
                    signal = "WAIT"
                    guardrail_triggered = True

    # 3. Advisory checks & deterministic pips for surviving BUY / SELL
    if signal in ("BUY", "SELL"):
        assert entry is not None and stop_loss is not None
        tp1 = take_profit[0]
        risk_dist = abs(entry - stop_loss)

        if raw.confidence < 50:
            warnings.append(
                f"Low confidence ({raw.confidence}/100); setups below 50 usually warrant WAIT."
            )

        if asset_type == "crypto":
            stop_pct = risk_dist / entry
            if stop_pct < 0.005:
                warnings.append(
                    f"Crypto stop distance ({stop_pct * 100:.2f}%) is very tight (<0.5%); "
                    "consider wider structure/ATR stop for crypto volatility."
                )

        if stop_method is None:
            warnings.append(
                "Stop placement method (structure/atr/both) was not specified; verify stop manually."
            )

        if asset_type == "forex":
            pip_size = 0.01 if "JPY" in symbol.upper() else 0.0001
            pips = PipsInfo(
                stop=round(risk_dist / pip_size, 2),
                tp1=round(abs(tp1 - entry) / pip_size, 2),
            )
        else:
            pips = None

    # 3b. Live market context guardrails (price cross-check & high-impact news)
    if (
        signal in ("BUY", "SELL")
        and _is_finite_positive(live_price)
        and (_is_finite_positive(raw.current_price) or _is_finite_positive(entry))
    ):
        assert live_price is not None
        ref_price = raw.current_price if _is_finite_positive(raw.current_price) else entry
        assert ref_price is not None
        dev_pct = abs(ref_price - live_price) / live_price * 100.0
        if dev_pct > max_price_deviation_pct:
            msg = (
                f"Chart price ({ref_price}) deviates {dev_pct:.2f}% from live market price ({live_price}), "
                f"exceeding {max_price_deviation_pct:.1f}% limit; downgraded to WAIT."
            )
            validation_errors.append(msg)
            warnings.append(msg)
            signal = "WAIT"
            guardrail_triggered = True
        elif dev_pct > 0.5:
            warnings.append(
                f"Chart price ({ref_price}) differs {dev_pct:.2f}% from live price ({live_price}); verify screenshot recency."
            )

    if high_impact_imminent:
        warnings.append(
            "High-impact economic event scheduled within 60 minutes; expect spread spikes and slippage."
        )

    if is_boom_or_crash(symbol) and signal in ("BUY", "SELL"):
        warnings.append(
            "Deriv Boom/Crash spike slippage risk: Stop Losses placed against spike direction can gap past SL. Consider reduced risk (0.25%-0.5%)."
        )

    # 4. Enforce WAIT contract: entry, stop_loss, take_profit, risk_reward, pips -> null / []
    if signal == "WAIT":
        entry = None
        entry_type = None
        stop_loss = None
        stop_method = None
        take_profit = []
        recomputed_rr = None
        pips = None

    return ValidatedTradePlan(
        chart_readable=raw.chart_readable,
        signal=signal,
        original_signal=original_signal,
        confidence=raw.confidence,
        trend=raw.trend,
        current_price=raw.current_price,
        entry=entry,
        entry_type=entry_type,
        stop_loss=stop_loss,
        stop_method=stop_method,
        take_profit=take_profit,
        risk_reward=recomputed_rr,
        pips=pips,
        key_levels=raw.key_levels,
        patterns_detected=raw.patterns_detected,
        indicators_read=raw.indicators_read,
        reasoning=raw.reasoning,
        invalidation=raw.invalidation,
        warnings=_dedupe_preserve_order(warnings),
        guardrail_triggered=guardrail_triggered,
        validation_errors=_dedupe_preserve_order(validation_errors),
    )
