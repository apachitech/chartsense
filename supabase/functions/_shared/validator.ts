import type {
  AssetType,
  EntryType,
  PipsInfo,
  RawTradePlan,
  SignalType,
  StopMethodType,
  TrendType,
  ValidatedTradePlan,
} from "./types.ts";

function dedupePreserveOrder(items: string[]): string[] {
  const seen = new Set<string>();
  const result: string[] = [];
  for (const item of items) {
    const cleaned = item.trim();
    if (cleaned && !seen.has(cleaned)) {
      seen.add(cleaned);
      result.push(cleaned);
    }
  }
  return result;
}

function isFinitePositive(value: number | null | undefined): value is number {
  return typeof value === "number" && Number.isFinite(value) && value > 0;
}

function toFiniteNumberOrNull(value: unknown): number | null {
  if (value === null || value === undefined || value === "") return null;
  const num = Number(value);
  return Number.isFinite(num) ? num : null;
}

function toNumberArray(value: unknown): number[] {
  if (!Array.isArray(value)) return [];
  const out: number[] = [];
  for (const item of value) {
    const num = Number(item);
    if (Number.isFinite(num)) out.push(num);
  }
  return out;
}

function toStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((v) => String(v)).filter((s) => s.trim().length > 0);
}

function normalizeIndicators(
  value: unknown
): Record<string, string | number | boolean> {
  if (!value) return {};
  if (Array.isArray(value)) {
    const result: Record<string, string | number | boolean> = {};
    for (const item of value) {
      if (
        item &&
        typeof item === "object" &&
        "name" in item &&
        "value" in item
      ) {
        const name = String((item as Record<string, unknown>).name).trim();
        const val = (item as Record<string, unknown>).value;
        if (
          name &&
          (typeof val === "string" ||
            typeof val === "number" ||
            typeof val === "boolean")
        ) {
          result[name] = val;
        }
      }
    }
    return result;
  }
  if (typeof value === "object") {
    const result: Record<string, string | number | boolean> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      if (
        typeof v === "string" ||
        typeof v === "number" ||
        typeof v === "boolean"
      ) {
        result[k] = v;
      } else if (v !== null && v !== undefined) {
        result[k] = String(v);
      }
    }
    return result;
  }
  return {};
}

function normalizeSignal(raw: unknown): SignalType {
  if (typeof raw === "string") {
    const sig = raw.trim().toUpperCase();
    if (sig === "BUY" || sig === "LONG") return "BUY";
    if (sig === "SELL" || sig === "SHORT") return "SELL";
    if (
      sig === "WAIT" ||
      sig === "HOLD" ||
      sig === "NEUTRAL" ||
      sig === "NO_TRADE" ||
      sig === "NO TRADE" ||
      sig === "NONE"
    ) {
      return "WAIT";
    }
  }
  return "WAIT";
}

function normalizeTrend(raw: unknown): TrendType {
  if (typeof raw === "string") {
    const tr = raw.trim().toLowerCase();
    if (tr === "uptrend" || tr === "bullish") return "uptrend";
    if (tr === "downtrend" || tr === "bearish") return "downtrend";
    if (tr === "range" || tr === "sideways" || tr === "ranging" || tr === "consolidation") {
      return "range";
    }
  }
  return "range";
}

function normalizeEntryType(raw: unknown): EntryType | null {
  if (typeof raw !== "string" || !raw.trim()) return null;
  const cleaned = raw.trim().toLowerCase();
  if (
    cleaned === "market" ||
    cleaned === "limit_retest" ||
    cleaned === "breakout"
  ) {
    return cleaned;
  }
  return null;
}

function normalizeStopMethod(raw: unknown): StopMethodType | null {
  if (typeof raw !== "string" || !raw.trim()) return null;
  const cleaned = raw.trim().toLowerCase();
  if (cleaned === "structure_and_atr" || cleaned === "both") return "both";
  if (cleaned === "structure" || cleaned === "atr") return cleaned;
  return null;
}

export function normalizeRawPlan(data: Record<string, unknown>): RawTradePlan {
  const chartReadable =
    typeof data.chart_readable === "boolean"
      ? data.chart_readable
      : typeof data.price_axis_readable === "boolean"
      ? data.price_axis_readable
      : true;

  const confRaw = Number(data.confidence);
  const confidence = Number.isFinite(confRaw)
    ? Math.max(0, Math.min(100, Math.round(confRaw)))
    : 0;

  const rawLevels =
    data.key_levels && typeof data.key_levels === "object"
      ? (data.key_levels as Record<string, unknown>)
      : {};

  let pips: PipsInfo | null = null;
  if (data.pips && typeof data.pips === "object") {
    const p = data.pips as Record<string, unknown>;
    const stop = toFiniteNumberOrNull(p.stop);
    const tp1 = toFiniteNumberOrNull(p.tp1);
    if (stop !== null && tp1 !== null) {
      pips = { stop, tp1 };
    }
  }

  return {
    chart_readable: chartReadable,
    signal: normalizeSignal(data.signal),
    confidence,
    trend: normalizeTrend(data.trend),
    current_price: toFiniteNumberOrNull(data.current_price),
    entry: toFiniteNumberOrNull(data.entry),
    entry_type: normalizeEntryType(data.entry_type),
    stop_loss: toFiniteNumberOrNull(data.stop_loss),
    stop_method: normalizeStopMethod(data.stop_method),
    take_profit: toNumberArray(data.take_profit),
    risk_reward: toFiniteNumberOrNull(data.risk_reward),
    pips,
    key_levels: {
      support: toNumberArray(rawLevels.support),
      resistance: toNumberArray(rawLevels.resistance),
    },
    patterns_detected: toStringArray(data.patterns_detected),
    indicators_read: normalizeIndicators(data.indicators_read),
    reasoning:
      typeof data.reasoning === "string" && data.reasoning.trim()
        ? data.reasoning.trim()
        : "No reasoning provided.",
    invalidation:
      typeof data.invalidation === "string" && data.invalidation.trim()
        ? data.invalidation.trim()
        : "Setup is invalidated if price breaks key structure.",
    warnings: toStringArray(data.warnings),
  };
}

export function validateTradePlan(
  raw: RawTradePlan,
  minRr: number = 1.5,
  assetType: AssetType = "forex",
  symbol: string = "",
  livePrice: number | null = null,
  maxPriceDeviationPct: number = 3.0,
  highImpactImminent: boolean = false
): ValidatedTradePlan {
  const originalSignal = raw.signal;
  let signal: SignalType = raw.signal;
  const warnings = [...raw.warnings];
  const validationErrors: string[] = [];
  let guardrailTriggered = false;

  let entry = raw.entry;
  let entryType = raw.entry_type;
  let stopLoss = raw.stop_loss;
  let stopMethod = raw.stop_method;
  let takeProfit = [...raw.take_profit];
  let recomputedRr: number | null = null;
  let pips: PipsInfo | null = null;

  // 1. Chart & price-axis readability guardrail
  if (!raw.chart_readable) {
    const msg =
      "Chart or price axis is unreadable or cropped; returning WAIT instead of guessing prices.";
    if (originalSignal === "BUY" || originalSignal === "SELL") {
      signal = "WAIT";
      guardrailTriggered = true;
      validationErrors.push(msg);
    }
    const hasAxisWarning = warnings.some((w) => {
      const lower = w.toLowerCase();
      return (
        lower.includes("axis") ||
        lower.includes("cropped") ||
        lower.includes("readable") ||
        lower.includes("scale")
      );
    });
    if (!hasAxisWarning) {
      warnings.push(msg);
    }
  }

  // 2. Directional side, numeric validity, and R:R validation for BUY / SELL
  if (signal === "BUY" || signal === "SELL") {
    if (!isFinitePositive(entry) || !isFinitePositive(stopLoss)) {
      const msg =
        "Missing or non-positive entry/stop_loss price; downgraded to WAIT.";
      validationErrors.push(msg);
      warnings.push(msg);
      signal = "WAIT";
      guardrailTriggered = true;
    } else if (
      takeProfit.length === 0 ||
      !takeProfit.every((tp) => isFinitePositive(tp))
    ) {
      const msg =
        "Missing or invalid take_profit target(s); downgraded to WAIT.";
      validationErrors.push(msg);
      warnings.push(msg);
      signal = "WAIT";
      guardrailTriggered = true;
    } else if (entry === stopLoss) {
      const msg =
        "Entry equals stop_loss (zero risk distance); downgraded to WAIT.";
      validationErrors.push(msg);
      warnings.push(msg);
      signal = "WAIT";
      guardrailTriggered = true;
    } else {
      const tp1 = takeProfit[0];

      if (signal === "BUY") {
        if (!(stopLoss < entry && entry < tp1)) {
          const msg = `Invalid BUY levels (require stop_loss < entry < take_profit[0], got SL=${stopLoss}, Entry=${entry}, TP1=${tp1}); downgraded to WAIT.`;
          validationErrors.push(msg);
          warnings.push(msg);
          signal = "WAIT";
          guardrailTriggered = true;
        } else if (
          takeProfit.some(
            (tp, i) => i < takeProfit.length - 1 && tp >= takeProfit[i + 1]
          )
        ) {
          const msg =
            "BUY take_profit targets must be strictly ascending; downgraded to WAIT.";
          validationErrors.push(msg);
          warnings.push(msg);
          signal = "WAIT";
          guardrailTriggered = true;
        }
      } else if (signal === "SELL") {
        if (!(stopLoss > entry && entry > tp1)) {
          const msg = `Invalid SELL levels (require stop_loss > entry > take_profit[0], got SL=${stopLoss}, Entry=${entry}, TP1=${tp1}); downgraded to WAIT.`;
          validationErrors.push(msg);
          warnings.push(msg);
          signal = "WAIT";
          guardrailTriggered = true;
        } else if (
          takeProfit.some(
            (tp, i) => i < takeProfit.length - 1 && tp <= takeProfit[i + 1]
          )
        ) {
          const msg =
            "SELL take_profit targets must be strictly descending; downgraded to WAIT.";
          validationErrors.push(msg);
          warnings.push(msg);
          signal = "WAIT";
          guardrailTriggered = true;
        }
      }

      if (signal === "BUY" || signal === "SELL") {
        const riskDist = Math.abs(entry - stopLoss);
        const rewardDist = Math.abs(tp1 - entry);
        recomputedRr = Math.round((rewardDist / riskDist) * 100) / 100;

        if (recomputedRr < minRr) {
          const msg = `Computed risk/reward 1:${recomputedRr.toFixed(2)} is below minimum 1:${minRr.toFixed(2)}; downgraded to WAIT.`;
          validationErrors.push(msg);
          warnings.push(msg);
          signal = "WAIT";
          guardrailTriggered = true;
        }
      }
    }
  }

  // 3. Advisory checks & deterministic pips for surviving BUY / SELL
  if (
    (signal === "BUY" || signal === "SELL") &&
    isFinitePositive(entry) &&
    isFinitePositive(stopLoss) &&
    takeProfit.length > 0
  ) {
    const tp1 = takeProfit[0];
    const riskDist = Math.abs(entry - stopLoss);

    if (raw.confidence < 50) {
      warnings.push(
        `Low confidence (${raw.confidence}/100); setups below 50 usually warrant WAIT.`
      );
    }

    if (assetType === "crypto") {
      const stopPct = riskDist / entry;
      if (stopPct < 0.005) {
        warnings.push(
          `Crypto stop distance (${(stopPct * 100).toFixed(2)}%) is very tight (<0.5%); consider wider structure/ATR stop for crypto volatility.`
        );
      }
    }

    if (stopMethod === null) {
      warnings.push(
        "Stop placement method (structure/atr/both) was not specified; verify stop manually."
      );
    }

    if (assetType === "forex") {
      const pipSize = symbol.toUpperCase().includes("JPY") ? 0.01 : 0.0001;
      pips = {
        stop: Math.round((riskDist / pipSize) * 100) / 100,
        tp1: Math.round((Math.abs(tp1 - entry) / pipSize) * 100) / 100,
      };
    } else {
      pips = null;
    }
  }

  // 3b. Live market context guardrails (price cross-check & high-impact news)
  if (
    (signal === "BUY" || signal === "SELL") &&
    isFinitePositive(livePrice) &&
    (isFinitePositive(raw.current_price) || isFinitePositive(entry))
  ) {
    const refPrice = isFinitePositive(raw.current_price)
      ? raw.current_price
      : (entry as number);
    const devPct = (Math.abs(refPrice - livePrice) / livePrice) * 100;
    if (devPct > maxPriceDeviationPct) {
      const msg = `Chart price (${refPrice}) deviates ${devPct.toFixed(
        2
      )}% from live market price (${livePrice}), exceeding ${maxPriceDeviationPct.toFixed(
        1
      )}% limit; downgraded to WAIT.`;
      validationErrors.push(msg);
      warnings.push(msg);
      signal = "WAIT";
      guardrailTriggered = true;
    } else if (devPct > 0.5) {
      warnings.push(
        `Chart price (${refPrice}) differs ${devPct.toFixed(
          2
        )}% from live price (${livePrice}); verify screenshot recency.`
      );
    }
  }

  if (highImpactImminent) {
    warnings.push(
      "High-impact economic event scheduled within 60 minutes; expect spread spikes and slippage."
    );
  }

  const upperSym = symbol.toUpperCase();
  if (
    (upperSym.includes("BOOM") || upperSym.includes("CRASH")) &&
    (signal === "BUY" || signal === "SELL")
  ) {
    warnings.push(
      "Deriv Boom/Crash spike slippage risk: Stop Losses placed against spike direction can gap past SL. Consider reduced risk (0.25%-0.5%)."
    );
  }

  // 4. Enforce WAIT contract
  if (signal === "WAIT") {
    entry = null;
    entryType = null;
    stopLoss = null;
    stopMethod = null;
    takeProfit = [];
    recomputedRr = null;
    pips = null;
  }

  return {
    chart_readable: raw.chart_readable,
    signal,
    original_signal: originalSignal,
    confidence: raw.confidence,
    trend: raw.trend,
    current_price: raw.current_price,
    entry,
    entry_type: entryType,
    stop_loss: stopLoss,
    stop_method: stopMethod,
    take_profit: takeProfit,
    risk_reward: recomputedRr,
    pips,
    key_levels: raw.key_levels,
    patterns_detected: raw.patterns_detected,
    indicators_read: raw.indicators_read,
    reasoning: raw.reasoning,
    invalidation: raw.invalidation,
    warnings: dedupePreserveOrder(warnings),
    guardrail_triggered: guardrailTriggered,
    validation_errors: dedupePreserveOrder(validationErrors),
  };
}
