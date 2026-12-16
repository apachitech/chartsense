"""Loads and formats prompts/analysis_prompt.txt with trade, asset, and live market context."""

from app.config import PROMPTS_DIR
from app.schemas import AssetType, MarketContextData


def load_prompt_template() -> str:
    template_path = PROMPTS_DIR / "analysis_prompt.txt"
    return template_path.read_text(encoding="utf-8")


def build_analysis_prompt(
    asset_type: AssetType,
    symbol: str,
    timeframes: list[str],
    account_size: float,
    risk_percent: float,
    min_rr: float,
    market_context: MarketContextData | None = None,
) -> str:
    template = load_prompt_template()
    replacements = {
        "{{asset_type}}": asset_type,
        "{{symbol}}": symbol.upper(),
        "{{timeframe}}": ", ".join(timeframes),
        "{{account_size}}": f"{account_size:,.2f}",
        "{{risk_percent}}": f"{risk_percent:.2f}",
        "{{min_rr}}": f"{min_rr:.2f}",
    }
    rendered = template
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)

    if len(timeframes) > 1:
        rendered += (
            "\n\n## Multi-Timeframe Instructions\n"
            f"You are given {len(timeframes)} screenshots ordered by timeframe ({', '.join(timeframes)}). "
            "Combine them into the single JSON object above without adding any extra keys: use the higher "
            "timeframe(s) for dominant trend and key S/R bias, and the lower execution timeframe for entry, "
            "stop_loss, current_price, and key_levels. If timeframes conflict materially, return WAIT."
        )

    if market_context and market_context.live_price is not None:
        lines = [
            "\n\n## Live Market Context (Verified Real-Time Data)",
            f"- Source: {market_context.source}",
            f"- Live Price: {market_context.live_price}",
        ]
        if market_context.bid is not None and market_context.ask is not None:
            lines.append(
                f"- Live Bid / Ask: {market_context.bid} / {market_context.ask} (Spread: {market_context.spread_pips})"
            )
        if market_context.atr_14 is not None:
            lines.append(
                f"- Live ATR(14): {market_context.atr_14} ({market_context.volatility_pct or ''}% of price)"
            )
        if market_context.ema_20 is not None:
            lines.append(f"- Live EMA(20): {market_context.ema_20}")
        if (
            market_context.session_high is not None
            and market_context.session_low is not None
        ):
            lines.append(
                f"- Recent 24-bar High / Low: {market_context.session_high} / {market_context.session_low}"
            )
        if market_context.funding_rate is not None:
            lines.append(f"- Futures Funding Rate: {market_context.funding_rate}%")
        if market_context.high_impact_imminent:
            lines.append(
                "- WARNING: A HIGH-IMPACT economic event is scheduled within 60 minutes. Prefer WAIT or warn explicitly."
            )
        elif market_context.upcoming_news:
            top_ev = market_context.upcoming_news[0]
            lines.append(
                f"- Upcoming Event: {top_ev.currency} {top_ev.title} ({top_ev.impact}) in {top_ev.minutes_until}m"
            )
        lines.append(
            "- Cross-check your chart price reading against Live Price. If the chart screenshot is stale or mismatches wildly, warn or return WAIT."
        )
        rendered += "\n".join(lines)

    return rendered
