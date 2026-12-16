import assert from "node:assert/strict";
import test from "node:test";
import { bytesToBase64 } from "../functions/_shared/base64.ts";
import { buildAnalysisPrompt } from "../functions/_shared/prompt.ts";
import {
  GeminiVisionProvider,
  isRetryableGeminiError,
} from "../functions/_shared/providers.ts";
import { calculatePositionSizing } from "../functions/_shared/sizing.ts";
import type { RawTradePlan } from "../functions/_shared/types.ts";
import {
  normalizeRawPlan,
  validateTradePlan,
} from "../functions/_shared/validator.ts";

function basePlan(overrides: Partial<RawTradePlan> = {}): RawTradePlan {
  return {
    chart_readable: true,
    signal: "BUY",
    confidence: 80,
    trend: "uptrend",
    current_price: 1.0852,
    entry: 1.085,
    entry_type: "market",
    stop_loss: 1.082,
    stop_method: "structure",
    take_profit: [1.091, 1.094],
    risk_reward: 2.0,
    pips: { stop: 30, tp1: 60 },
    key_levels: { support: [1.082], resistance: [1.091] },
    patterns_detected: ["Higher Low Pullback"],
    indicators_read: { "EMA 20": "1.0842" },
    reasoning: "Structure-based stop below swing low.",
    invalidation: "Close below 1.0820.",
    warnings: [],
    ...overrides,
  };
}

test("valid BUY recomputes R:R and Forex pips", () => {
  const raw = basePlan({ risk_reward: 99, pips: null });
  const validated = validateTradePlan(raw, 1.5, "forex", "EURUSD");
  assert.equal(validated.signal, "BUY");
  assert.equal(validated.guardrail_triggered, false);
  assert.equal(validated.risk_reward, 2.0);
  assert.deepEqual(validated.pips, { stop: 30, tp1: 60 });
});

test("valid SELL clears pips for crypto", () => {
  const raw = basePlan({
    signal: "SELL",
    trend: "downtrend",
    current_price: 63750,
    entry: 63800,
    entry_type: "limit_retest",
    stop_loss: 65200,
    stop_method: "both",
    take_profit: [61000, 59200],
    pips: { stop: 100, tp1: 200 },
  });
  const validated = validateTradePlan(raw, 1.5, "crypto", "BTCUSDT");
  assert.equal(validated.signal, "SELL");
  assert.equal(validated.risk_reward, 2.0);
  assert.equal(validated.pips, null);
});

test("invalid BUY SL above entry downgrades to WAIT and nulls trade fields", () => {
  const raw = basePlan({
    signal: "BUY",
    entry: 1.085,
    stop_loss: 1.088,
    take_profit: [1.091],
  });
  const validated = validateTradePlan(raw, 1.5, "forex", "EURUSD");
  assert.equal(validated.signal, "WAIT");
  assert.equal(validated.original_signal, "BUY");
  assert.equal(validated.guardrail_triggered, true);
  assert.equal(validated.entry, null);
  assert.equal(validated.stop_loss, null);
  assert.deepEqual(validated.take_profit, []);
  assert.equal(validated.risk_reward, null);
  assert.equal(validated.pips, null);
});

test("invalid SELL non-descending targets downgrades to WAIT", () => {
  const raw = basePlan({
    signal: "SELL",
    trend: "downtrend",
    entry: 100,
    stop_loss: 103,
    take_profit: [94, 96],
  });
  const validated = validateTradePlan(raw, 1.5, "stocks", "AAPL");
  assert.equal(validated.signal, "WAIT");
  assert.equal(validated.guardrail_triggered, true);
});

test("R:R below minimum downgrades to WAIT", () => {
  const raw = basePlan({
    signal: "BUY",
    entry: 1.085,
    stop_loss: 1.081,
    take_profit: [1.0895, 1.093],
    risk_reward: 3.0,
  });
  const validated = validateTradePlan(raw, 1.5, "forex", "EURUSD");
  assert.equal(validated.signal, "WAIT");
  assert.equal(validated.guardrail_triggered, true);
  assert.ok(validated.warnings.some((w) => w.toLowerCase().includes("below minimum")));
});

test("unreadable chart forces WAIT", () => {
  const raw = basePlan({ signal: "BUY", chart_readable: false });
  const validated = validateTradePlan(raw, 1.5, "forex", "EURUSD");
  assert.equal(validated.signal, "WAIT");
  assert.equal(validated.chart_readable, false);
  assert.equal(validated.guardrail_triggered, true);
});

test("crypto tight stop and low confidence emit warnings", () => {
  const raw = basePlan({
    signal: "BUY",
    confidence: 45,
    entry: 60000,
    stop_loss: 59880,
    take_profit: [60300, 60600],
  });
  const validated = validateTradePlan(raw, 1.5, "crypto", "BTCUSDT");
  assert.equal(validated.signal, "BUY");
  assert.ok(validated.warnings.some((w) => w.toLowerCase().includes("tight")));
  assert.ok(validated.warnings.some((w) => w.toLowerCase().includes("confidence")));
});

test("normalizeRawPlan handles aliases, array indicators, and null take_profit", () => {
  const normalized = normalizeRawPlan({
    price_axis_readable: true,
    signal: "hold",
    confidence: 60,
    trend: "sideways",
    stop_method: "structure_and_atr",
    take_profit: null,
    indicators_read: [{ name: "RSI(14)", value: "51" }],
    reasoning: "Range bound.",
    invalidation: "Breakout.",
    warnings: [],
  });
  assert.equal(normalized.signal, "WAIT");
  assert.equal(normalized.trend, "range");
  assert.equal(normalized.stop_method, "both");
  assert.deepEqual(normalized.take_profit, []);
  assert.deepEqual(normalized.indicators_read, { "RSI(14)": "51" });
});

test("position sizing computes Forex EURUSD/USDJPY, Crypto, and Stocks accurately", () => {
  const fx = calculatePositionSizing({
    assetType: "forex",
    symbol: "EURUSD",
    accountSize: 10000,
    riskPercent: 1,
    entry: 1.085,
    stopLoss: 1.082,
    takeProfit: [1.091, 1.094],
  });
  assert.equal(fx.stop_distance_pips, 30);
  assert.equal(fx.forex_lots, 0.333);

  const jpy = calculatePositionSizing({
    assetType: "forex",
    symbol: "USDJPY",
    accountSize: 10000,
    riskPercent: 1,
    entry: 150,
    stopLoss: 149.5,
    takeProfit: [151],
  });
  assert.equal(jpy.pip_size, 0.01);
  assert.equal(jpy.forex_lots, 0.3);

  const stocks = calculatePositionSizing({
    assetType: "stocks",
    symbol: "AAPL",
    accountSize: 25000,
    riskPercent: 1,
    entry: 224.5,
    stopLoss: 220.5,
    takeProfit: [232.5],
  });
  assert.equal(stocks.whole_units, 62);
  assert.equal(stocks.unit_label, "shares");

  const missing = calculatePositionSizing({
    assetType: "crypto",
    symbol: "BTCUSDT",
    accountSize: 10000,
    riskPercent: 1,
    entry: null,
    stopLoss: null,
    takeProfit: [],
  });
  assert.equal(missing.position_size, null);
});

test("buildAnalysisPrompt injects context and MTF instructions", () => {
  const prompt = buildAnalysisPrompt({
    assetType: "forex",
    symbol: "eurusd",
    timeframes: ["4H", "1H"],
    accountSize: 10000,
    riskPercent: 1,
    minRr: 1.5,
  });
  assert.ok(prompt.includes("EURUSD"));
  assert.ok(prompt.includes("4H, 1H"));
  assert.ok(prompt.includes("Multi-Timeframe Instructions"));
});

test("bytesToBase64 encodes large buffers safely without stack overflow", () => {
  const bytes = new Uint8Array(200_000);
  for (let i = 0; i < bytes.length; i++) {
    bytes[i] = i & 0xff;
  }
  const b64 = bytesToBase64(bytes);
  const roundTrip = Buffer.from(b64, "base64");
  assert.equal(roundTrip.length, bytes.length);
  assert.equal(roundTrip[12345], bytes[12345]);
});

test("live price deviation and imminent news trigger WAIT/warnings", () => {
  const raw = basePlan({ current_price: 1.085, entry: 1.085 });
  const validated = validateTradePlan(
    raw,
    1.5,
    "forex",
    "EURUSD",
    1.15,
    3.0,
    true
  );
  assert.equal(validated.signal, "WAIT");
  assert.equal(validated.guardrail_triggered, true);
  assert.ok(validated.warnings.some((w) => w.toLowerCase().includes("deviates")));
  assert.ok(validated.warnings.some((w) => w.toLowerCase().includes("high-impact")));
});

test("GeminiVisionProvider retries transient 503 high-demand errors and skips thought parts", async () => {
  assert.equal(
    isRetryableGeminiError(503, "This model is currently experiencing high demand."),
    true
  );
  assert.equal(isRetryableGeminiError(400, "API key not valid"), false);

  const origFetch = globalThis.fetch;
  const origSetTimeout = globalThis.setTimeout;
  let calls = 0;

  // Fast-forward retry delays inside unit test
  globalThis.setTimeout = ((fn: (...args: unknown[]) => void) =>
    origSetTimeout(fn, 0)) as typeof setTimeout;
  globalThis.fetch = (async () => {
    calls += 1;
    if (calls === 1) {
      return new Response(
        JSON.stringify({
          error: {
            message:
              "This model is currently experiencing high demand. Spikes in demand are usually temporary.",
          },
        }),
        { status: 503, headers: { "Content-Type": "application/json" } }
      );
    }
    return new Response(
      JSON.stringify({
        candidates: [
          {
            content: {
              parts: [
                { thought: true, text: "thinking scratchpad" },
                { text: JSON.stringify({ signal: "WAIT", confidence: 40 }) },
              ],
            },
          },
        ],
      }),
      { status: 200, headers: { "Content-Type": "application/json" } }
    );
  }) as typeof fetch;

  try {
    const provider = new GeminiVisionProvider("AIzaTestKeyForUnitTest", "gemini-3.5-flash-lite");
    const out = await provider.analyzeCharts(
      [{ data: new Uint8Array([1, 2, 3]), mimeType: "image/png", timeframe: "1H", filename: "c.png" }],
      "test prompt"
    );
    assert.equal(calls, 2);
    assert.equal(out.signal, "WAIT");
  } finally {
    globalThis.fetch = origFetch;
    globalThis.setTimeout = origSetTimeout;
  }
});
