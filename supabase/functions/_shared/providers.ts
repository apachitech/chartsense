import { bytesToBase64 } from "./base64.ts";
import type { AnalysisContext, ChartImageInput } from "./types.ts";

export class ProviderError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ProviderError";
  }
}

export interface VisionProvider {
  readonly name: string;
  analyzeCharts(
    images: ChartImageInput[],
    prompt: string,
    context?: AnalysisContext
  ): Promise<Record<string, unknown>>;
}

const GEMINI_RESPONSE_SCHEMA = {
  type: "OBJECT",
  properties: {
    chart_readable: { type: "BOOLEAN" },
    signal: { type: "STRING", enum: ["BUY", "SELL", "WAIT"] },
    confidence: { type: "INTEGER" },
    trend: { type: "STRING", enum: ["uptrend", "downtrend", "range"] },
    current_price: { type: "NUMBER", nullable: true },
    entry: { type: "NUMBER", nullable: true },
    entry_type: {
      type: "STRING",
      enum: ["market", "limit_retest", "breakout"],
      nullable: true,
    },
    stop_loss: { type: "NUMBER", nullable: true },
    stop_method: {
      type: "STRING",
      enum: ["structure", "atr", "both"],
      nullable: true,
    },
    take_profit: { type: "ARRAY", items: { type: "NUMBER" } },
    risk_reward: { type: "NUMBER", nullable: true },
    pips: {
      type: "OBJECT",
      nullable: true,
      properties: {
        stop: { type: "NUMBER" },
        tp1: { type: "NUMBER" },
      },
      required: ["stop", "tp1"],
    },
    key_levels: {
      type: "OBJECT",
      properties: {
        support: { type: "ARRAY", items: { type: "NUMBER" } },
        resistance: { type: "ARRAY", items: { type: "NUMBER" } },
      },
      required: ["support", "resistance"],
    },
    patterns_detected: { type: "ARRAY", items: { type: "STRING" } },
    indicators_read: {
      type: "ARRAY",
      items: {
        type: "OBJECT",
        properties: {
          name: { type: "STRING" },
          value: { type: "STRING" },
        },
        required: ["name", "value"],
      },
    },
    reasoning: { type: "STRING" },
    invalidation: { type: "STRING" },
    warnings: { type: "ARRAY", items: { type: "STRING" } },
  },
  required: [
    "chart_readable",
    "signal",
    "confidence",
    "trend",
    "take_profit",
    "key_levels",
    "patterns_detected",
    "indicators_read",
    "reasoning",
    "invalidation",
    "warnings",
  ],
};

function extractJsonObject(rawText: string): Record<string, unknown> {
  let cleaned = rawText.trim();
  if (cleaned.startsWith("```")) {
    cleaned = cleaned.replace(/^```(?:json)?\s*/i, "");
    cleaned = cleaned.replace(/\s*```$/, "");
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(cleaned);
  } catch (err) {
    throw new ProviderError(`Gemini returned invalid JSON: ${String(err)}`);
  }
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
    throw new ProviderError("Gemini response JSON root must be an object.");
  }
  return parsed as Record<string, unknown>;
}

export function isRetryableGeminiError(status: number, message: string): boolean {
  if ([429, 500, 502, 503, 504].includes(status)) return true;
  return /high demand|overloaded|temporarily unavailable|try again later|rate limit|resource_exhausted/i.test(
    message
  );
}

const RETRY_DELAYS_MS = [1500, 3500];

export class GeminiVisionProvider implements VisionProvider {
  readonly name = "gemini";
  private readonly apiKey: string;
  private readonly model: string;

  constructor(apiKey: string, model: string = "gemini-3.5-flash-lite") {
    const cleaned = (apiKey || "").trim();
    if (!cleaned || cleaned === "your_gemini_api_key_here") {
      throw new ProviderError(
        "GEMINI_API_KEY is missing. Set it in Supabase Edge Function secrets or Settings, or switch provider to 'mock'."
      );
    }
    this.apiKey = cleaned;
    this.model = (model || "").trim() || "gemini-3.5-flash-lite";
  }

  async analyzeCharts(
    images: ChartImageInput[],
    prompt: string
  ): Promise<Record<string, unknown>> {
    const parts: Array<Record<string, unknown>> = [{ text: prompt }];
    images.forEach((img, index) => {
      parts.push({
        text: `Chart #${index + 1} — Timeframe: ${img.timeframe} (filename: ${img.filename})`,
      });
      parts.push({
        inline_data: {
          mime_type: img.mimeType,
          data: bytesToBase64(img.data),
        },
      });
    });

    const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(
      this.model
    )}:generateContent?key=${encodeURIComponent(this.apiKey)}`;
    const bodyJson = JSON.stringify({
      contents: [{ role: "user", parts }],
      generationConfig: {
        temperature: 0.1,
        responseMimeType: "application/json",
        responseSchema: GEMINI_RESPONSE_SCHEMA,
      },
    });

    let payload: Record<string, unknown> = {};
    let lastError = "Gemini API request failed.";
    const maxAttempts = RETRY_DELAYS_MS.length + 1;

    for (let attempt = 1; attempt <= maxAttempts; attempt++) {
      let response: Response;
      try {
        response = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: bodyJson,
        });
      } catch (err) {
        lastError = `Gemini API network error: ${String(err)}`;
        if (attempt < maxAttempts) {
          await new Promise((r) => setTimeout(r, RETRY_DELAYS_MS[attempt - 1]));
          continue;
        }
        throw new ProviderError(lastError);
      }

      payload = (await response.json().catch(() => ({}))) as Record<
        string,
        unknown
      >;
      if (response.ok) {
        break;
      }

      const errObj = payload.error as Record<string, unknown> | undefined;
      const msg = String(errObj?.message || `HTTP ${response.status}`);
      lastError = `Gemini API request failed: ${msg}`;
      if (attempt < maxAttempts && isRetryableGeminiError(response.status, msg)) {
        await new Promise((r) => setTimeout(r, RETRY_DELAYS_MS[attempt - 1]));
        continue;
      }
      throw new ProviderError(lastError);
    }

    const candidates = payload.candidates as
      | Array<Record<string, unknown>>
      | undefined;
    const first = candidates?.[0];
    const content = first?.content as Record<string, unknown> | undefined;
    const contentParts = content?.parts as
      | Array<Record<string, unknown>>
      | undefined;
    const text = (
      contentParts?.find((p) => typeof p.text === "string" && !p.thought)
        ?.text ?? contentParts?.find((p) => typeof p.text === "string")?.text
    ) as string | undefined;

    if (!text) {
      throw new ProviderError("Gemini API returned an empty response.");
    }
    return extractJsonObject(text);
  }
}

export class MockVisionProvider implements VisionProvider {
  readonly name = "mock";

  async analyzeCharts(
    images: ChartImageInput[],
    _prompt: string,
    context?: AnalysisContext
  ): Promise<Record<string, unknown>> {
    const symbol = (context?.symbol || "").toUpperCase();
    const assetType = (context?.assetType || "forex").toLowerCase();
    const timeframes = context?.timeframes || images.map((i) => i.timeframe);
    const filenames = images.map((i) => i.filename.toLowerCase()).join(" ");

    if (filenames.includes("cropped") || filenames.includes("no_axis")) {
      return {
        chart_readable: false,
        signal: "WAIT",
        confidence: 15,
        trend: "range",
        current_price: null,
        entry: null,
        entry_type: null,
        stop_loss: null,
        stop_method: null,
        take_profit: [],
        risk_reward: null,
        pips: null,
        key_levels: { support: [], resistance: [] },
        patterns_detected: [],
        indicators_read: {},
        reasoning:
          "The right-hand price axis is cropped or unreadable, so at least 3 price labels cannot be verified. Without a legible scale, exact current price and risk levels cannot be determined.",
        invalidation:
          "Upload an uncropped screenshot with a legible price axis.",
        warnings: [
          "Price axis is cropped or unreadable; returning WAIT instead of estimating prices.",
        ],
      };
    }

    const mtfNote =
      timeframes.length > 1
        ? ` Multi-timeframe alignment reviewed across ${timeframes.join(", ")}.`
        : "";

    if (
      symbol.includes("BTC") ||
      filenames.includes("btcusdt") ||
      filenames.includes("downtrend") ||
      assetType === "crypto"
    ) {
      return {
        chart_readable: true,
        signal: "SELL",
        confidence: 79,
        trend: "downtrend",
        current_price: 63750,
        entry: 63800,
        entry_type: "limit_retest",
        stop_loss: 65200,
        stop_method: "both",
        take_profit: [61000, 59200],
        risk_reward: 2.0,
        pips: null,
        key_levels: {
          support: [61000, 59200],
          resistance: [64500, 66200],
        },
        patterns_detected: ["Lower-High Breakdown", "Bearish Retest"],
        indicators_read: {
          "EMA 20": "roughly 64450, falling above price",
          "ATR(14)": "1120",
        },
        reasoning:
          "Price is printing lower highs and lower lows below the falling EMA 20 near 64,450 after rejecting 64,500 resistance. A limit retest entry near 63,800 keeps the stop loss at 65,200 using both swing structure and ATR(14) (~1,120) for crypto volatility." +
          mtfNote,
        invalidation:
          "A decisive 4H candle close above the 65,200 lower-high invalidates the bearish setup.",
        warnings: [
          "Crypto volatility is elevated; avoid tightening stop inside 1x ATR.",
        ],
      };
    }

    return {
      chart_readable: true,
      signal: "BUY",
      confidence: 81,
      trend: "uptrend",
      current_price: 1.0852,
      entry: 1.085,
      entry_type: "market",
      stop_loss: 1.082,
      stop_method: "structure",
      take_profit: [1.091, 1.094],
      risk_reward: 2.0,
      pips: { stop: 30, tp1: 60 },
      key_levels: {
        support: [1.0825, 1.079],
        resistance: [1.091, 1.0945],
      },
      patterns_detected: ["Higher Low Pullback"],
      indicators_read: {
        "EMA 20": "1.0842, rising below price",
        "RSI(14)": "58.2, bullish momentum",
      },
      reasoning:
        "Price maintains an uptrend of higher highs and higher lows, pulling back cleanly to the rising EMA 20 (1.0842) and 1.0825 support. Entry at 1.0850 with a structure-based stop loss at 1.0820 risks 30 pips against a 60-pip TP1 at 1.0910 (1:2.0 R:R)." +
        mtfNote,
      invalidation:
        "A candle close below the 1.0820 swing low breaks bullish structure.",
      warnings: ["Upcoming economic news releases are not visible on the chart."],
    };
  }
}

export function getVisionProvider(
  providerName: string,
  apiKey: string = "",
  model: string = "gemini-3.5-flash-lite"
): VisionProvider {
  const normalized = (providerName || "gemini").trim().toLowerCase();
  if (normalized === "gemini") {
    return new GeminiVisionProvider(apiKey, model);
  }
  if (normalized === "mock") {
    return new MockVisionProvider();
  }
  throw new ProviderError(`Unsupported vision provider: '${providerName}'.`);
}
