import type { MarketContextData } from "./market_context.ts";
import type { AssetType } from "./types.ts";

export const ANALYSIS_PROMPT_TEMPLATE = `You are a disciplined technical analyst reviewing a trading chart screenshot.
Your job is to produce a cautious, structured trade plan, or to say WAIT when
the chart does not justify a trade. You are not trying to always give a signal.
Protecting the user's capital matters more than producing a trade.

## Context from the user
- Asset type: {{asset_type}}
- Symbol: {{symbol}}
- Timeframe: {{timeframe}}
- Account size: {{account_size}}
- Risk per trade: {{risk_percent}}%
- Minimum risk/reward: {{min_rr}}

## Step 1: Verify the chart is readable
Before any analysis, check:
1. Is the price axis visible and legible? Can you read at least 3 price labels?
2. Are the candles clear (not too zoomed out or cropped)?
3. Does the symbol/timeframe visible in the image match the user's input?
If the price axis is unreadable, cropped, or you are unsure of the scale,
return signal "WAIT" with a warning explaining why. Do NOT estimate prices
without a readable axis.

## Step 2: Read only what is visible
- List indicators actually shown on the chart (EMA, RSI, MACD, volume,
  Bollinger Bands, etc.) and read their current state.
- Never mention or assume an indicator that is not visible.
- If you read a value approximately, say so (e.g. "RSI roughly 62").
- Identify the current price as the last candle's close, read from the axis.

## Step 3: Analyze market structure
- Trend: higher highs/higher lows (uptrend), lower highs/lower lows
  (downtrend), or range. State your evidence.
- Key levels: the clearest support and resistance zones, taken from visible
  swing highs/lows and areas where price reacted multiple times. Give zones as
  prices read from the axis.
- Patterns: only report patterns you can clearly point to (e.g. double top,
  breakout and retest, flag). If a pattern is ambiguous, do not report it.
- Momentum and volume: note confirmations or divergences if visible.

## Step 4: Decide the signal
- BUY: structure, momentum, and level context agree on the upside.
- SELL: structure, momentum, and level context agree on the downside.
- WAIT: signals conflict, price is mid-range with no edge, the chart is
  unclear, or the minimum risk/reward cannot be met.
Prefer WAIT over a weak setup. Set confidence honestly (0-100). Anything below
50 should usually be WAIT.

## Step 5: Build the trade plan (only if BUY or SELL)
- Entry: a specific price, either the current price or a level to wait for
  (retest, pullback). State which.
- Stop loss: place it beyond the nearest invalidating structure (swing low for
  BUY, swing high for SELL), with a small buffer. If an ATR is visible, you may
  use it. Set "stop_method" to "structure", "atr", or "both".
- Asset adjustments:
  - forex: also give distances in pips
  - crypto: allow wider stops for volatility
  - stocks / indices / commodities: use the instrument's natural price units
- Take profit: TP1 at the nearest meaningful opposing level, TP2 at the next
  one. Never place a target beyond a major level that price is likely to
  reject from without saying so.
- Compute risk_reward as (TP1 distance) / (stop distance).
- Direction check: for BUY, stop_loss < entry < take_profit. For SELL,
  take_profit < entry < stop_loss. If your numbers violate this, fix them or
  return WAIT.
- If risk_reward is below {{min_rr}}, return WAIT and explain in warnings.

## Step 6: Invalidation and warnings
- invalidation: one sentence on what price action would prove the setup wrong.
- warnings: list any uncertainty, such as an approximate axis reading, an
  upcoming event you cannot see, low-timeframe noise, or counter-trend risk.

## Output format
Respond with ONLY valid JSON. No markdown, no code fences, no text before or
after. Use this exact schema:

{
  "chart_readable": true | false,
  "signal": "BUY" | "SELL" | "WAIT",
  "confidence": 0-100,
  "trend": "uptrend" | "downtrend" | "range",
  "current_price": number | null,
  "entry": number | null,
  "entry_type": "market" | "limit_retest" | "breakout" | null,
  "stop_loss": number | null,
  "stop_method": "structure" | "atr" | "both" | null,
  "take_profit": [number, number] | [],
  "risk_reward": number | null,
  "pips": { "stop": number, "tp1": number } | null,
  "key_levels": { "support": [number], "resistance": [number] },
  "patterns_detected": [string],
  "indicators_read": { "name": "state" },
  "reasoning": "3-5 sentences, evidence-based",
  "invalidation": string,
  "warnings": [string]
}

For WAIT, set entry, stop_loss, take_profit, risk_reward, and pips to null or
empty, and put the reason in reasoning and warnings.

## Hard rules
- Never fabricate prices, indicators, or patterns.
- Never promise outcomes or use words like "guaranteed" or "sure".
- If unsure, choose WAIT.
- Do not output anything except the JSON object.`;

export function buildAnalysisPrompt(params: {
  assetType: AssetType;
  symbol: string;
  timeframes: string[];
  accountSize: number;
  riskPercent: number;
  minRr: number;
  marketContext?: MarketContextData | null;
}): string {
  const {
    assetType,
    symbol,
    timeframes,
    accountSize,
    riskPercent,
    minRr,
    marketContext,
  } = params;

  const replacements: Record<string, string> = {
    "{{asset_type}}": assetType,
    "{{symbol}}": symbol.toUpperCase(),
    "{{timeframe}}": timeframes.join(", "),
    "{{account_size}}": accountSize.toLocaleString("en-US", {
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }),
    "{{risk_percent}}": riskPercent.toFixed(2),
    "{{min_rr}}": minRr.toFixed(2),
  };

  let rendered = ANALYSIS_PROMPT_TEMPLATE;
  for (const [placeholder, value] of Object.entries(replacements)) {
    rendered = rendered.split(placeholder).join(value);
  }

  if (timeframes.length > 1) {
    rendered +=
      "\n\n## Multi-Timeframe Instructions\n" +
      `You are given ${timeframes.length} screenshots ordered by timeframe (${timeframes.join(", ")}). ` +
      "Combine them into the single JSON object above without adding any extra keys: use the higher " +
      "timeframe(s) for dominant trend and key S/R bias, and the lower execution timeframe for entry, " +
      "stop_loss, current_price, and key_levels. If timeframes conflict materially, return WAIT.";
  }

  if (marketContext && marketContext.live_price !== null) {
    const lines = [
      "\n\n## Live Market Context (Verified Real-Time Data)",
      `- Source: ${marketContext.source}`,
      `- Live Price: ${marketContext.live_price}`,
    ];
    if (marketContext.atr_14 !== null) {
      lines.push(
        `- Live ATR(14): ${marketContext.atr_14} (${marketContext.volatility_pct ?? ""}% of price)`
      );
    }
    if (marketContext.ema_20 !== null) {
      lines.push(`- Live EMA(20): ${marketContext.ema_20}`);
    }
    if (
      marketContext.session_high !== null &&
      marketContext.session_low !== null
    ) {
      lines.push(
        `- Recent 24-bar High / Low: ${marketContext.session_high} / ${marketContext.session_low}`
      );
    }
    if (marketContext.funding_rate !== null) {
      lines.push(`- Futures Funding Rate: ${marketContext.funding_rate}%`);
    }
    if (marketContext.high_impact_imminent) {
      lines.push(
        "- WARNING: A HIGH-IMPACT economic event is scheduled within 60 minutes. Prefer WAIT or warn explicitly."
      );
    } else if (marketContext.upcoming_news.length > 0) {
      const ev = marketContext.upcoming_news[0];
      lines.push(
        `- Upcoming Event: ${ev.currency} ${ev.title} (${ev.impact}) in ${ev.minutes_until}m`
      );
    }
    lines.push(
      "- Cross-check your chart price reading against Live Price. If the chart screenshot is stale or mismatches wildly, warn or return WAIT."
    );
    rendered += lines.join("\n");
  }

  return rendered;
}
