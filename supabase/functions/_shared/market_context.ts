import type { AssetType } from "./types.ts";

export interface NewsEvent {
  title: string;
  currency: string;
  impact: string;
  event_time: string;
  minutes_until: number;
}

export interface MarketContextData {
  symbol: string;
  asset_type: AssetType;
  timeframe: string;
  source: string;
  live_price: number | null;
  bid: number | null;
  ask: number | null;
  spread_pips: number | null;
  atr_14: number | null;
  ema_20: number | null;
  session_high: number | null;
  session_low: number | null;
  volatility_pct: number | null;
  funding_rate: number | null;
  upcoming_news: NewsEvent[];
  high_impact_imminent: boolean;
  fetched_at: string;
  error?: string | null;
}

const YAHOO_INDEX_MAP: Record<string, string> = {
  US100: "^NDX",
  NAS100: "^NDX",
  NDX: "^NDX",
  SPX500: "^GSPC",
  SPX: "^GSPC",
  US500: "^GSPC",
  US30: "^DJI",
  DJI: "^DJI",
  DAX40: "^GDAXI",
  GER40: "^GDAXI",
  UK100: "^FTSE",
};

const YAHOO_COMMODITY_MAP: Record<string, string> = {
  XAUUSD: "GC=F",
  GOLD: "GC=F",
  XAGUSD: "SI=F",
  SILVER: "SI=F",
  USOIL: "CL=F",
  WTI: "CL=F",
  UKOIL: "BZ=F",
  BRENT: "BZ=F",
  NATGAS: "NG=F",
};

const YAHOO_INTERVAL_MAP: Record<string, [string, string]> = {
  "1M": ["1m", "1d"],
  "5M": ["5m", "5d"],
  "15M": ["15m", "5d"],
  "30M": ["30m", "5d"],
  "1H": ["60m", "1mo"],
  "4H": ["60m", "1mo"],
  "1D": ["1d", "6mo"],
  "1W": ["1wk", "2y"],
};

const BINANCE_INTERVAL_MAP: Record<string, string> = {
  "1M": "1m",
  "5M": "5m",
  "15M": "15m",
  "30M": "30m",
  "1H": "1h",
  "4H": "4h",
  "1D": "1d",
  "1W": "1w",
};

export function mapSymbolToYahoo(assetType: AssetType, symbol: string): string {
  const clean = symbol.toUpperCase().replace(/[^A-Z0-9^.-]/g, "");
  if (assetType === "forex") {
    return `${clean.replace("=X", "")}=X`;
  }
  if (assetType === "crypto") {
    if (clean.endsWith("USDT")) return `${clean.slice(0, -4)}-USD`;
    if (clean.endsWith("USD") && !clean.includes("-")) {
      return `${clean.slice(0, -3)}-USD`;
    }
    return clean;
  }
  if (assetType === "indices") return YAHOO_INDEX_MAP[clean] || clean;
  if (assetType === "commodities") return YAHOO_COMMODITY_MAP[clean] || clean;
  return clean;
}

export function mapSymbolToBinance(symbol: string): string {
  const clean = symbol.toUpperCase().replace(/[^A-Z0-9]/g, "");
  if (
    clean.endsWith("USDT") ||
    clean.endsWith("USDC") ||
    clean.endsWith("BUSD")
  ) {
    return clean;
  }
  if (clean.endsWith("USD")) return `${clean.slice(0, -3)}USDT`;
  return `${clean}USDT`;
}

export function computeAtr14(
  highs: number[],
  lows: number[],
  closes: number[],
  period = 14
): number | null {
  const n = Math.min(highs.length, lows.length, closes.length);
  if (n < period + 1) return null;
  const trs: number[] = [];
  for (let i = 1; i < n; i++) {
    const h = highs[i];
    const l = lows[i];
    const prevC = closes[i - 1];
    trs.push(Math.max(h - l, Math.abs(h - prevC), Math.abs(l - prevC)));
  }
  const recent = trs.slice(-period);
  if (recent.length < period) return null;
  const avg = recent.reduce((a, b) => a + b, 0) / period;
  return Math.round(avg * 1_000_000) / 1_000_000;
}

export function computeEma(closes: number[], period = 20): number | null {
  if (closes.length < period) return null;
  const k = 2 / (period + 1);
  let ema = closes.slice(0, period).reduce((a, b) => a + b, 0) / period;
  for (let i = period; i < closes.length; i++) {
    ema = closes[i] * k + ema * (1 - k);
  }
  return Math.round(ema * 1_000_000) / 1_000_000;
}

export function filterRelevantNews(
  rawEvents: Array<Record<string, unknown>>,
  assetType: AssetType,
  symbol: string,
  nowMs: number = Date.now()
): { upcoming: NewsEvent[]; imminent: boolean } {
  const clean = symbol.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const currencies = new Set<string>(["USD"]);
  if (assetType === "forex" && clean.length >= 6) {
    currencies.clear();
    currencies.add(clean.slice(0, 3));
    currencies.add(clean.slice(3, 6));
  }

  const upcoming: NewsEvent[] = [];
  let imminent = false;

  for (const ev of rawEvents) {
    const impact = String(ev.impact || "").trim();
    if (!["high", "medium"].includes(impact.toLowerCase())) continue;
    const country = String(ev.country || "").trim().toUpperCase();
    if (!currencies.has(country)) continue;
    const dateStr = String(ev.date || "").trim();
    if (!dateStr) continue;
    const parsedMs = Date.parse(dateStr);
    if (!Number.isFinite(parsedMs)) continue;

    const minutesUntil = Math.round((parsedMs - nowMs) / 60_000);
    if (minutesUntil >= -15 && minutesUntil <= 24 * 60) {
      upcoming.push({
        title: String(ev.title || "Economic Event"),
        currency: country,
        impact,
        event_time: new Date(parsedMs).toISOString(),
        minutes_until: minutesUntil,
      });
      if (
        impact.toLowerCase() === "high" &&
        minutesUntil >= -15 &&
        minutesUntil <= 60
      ) {
        imminent = true;
      }
    }
  }

  upcoming.sort((a, b) => a.minutes_until - b.minutes_until);
  return { upcoming: upcoming.slice(0, 6), imminent };
}

export async function fetchMarketContext(
  assetType: AssetType,
  symbol: string,
  timeframe: string
): Promise<MarketContextData> {
  const cleanSym = symbol.toUpperCase().trim();
  const nowIso = new Date().toISOString();
  let ohlcv: {
    source: string;
    live_price: number;
    atr_14: number | null;
    ema_20: number | null;
    session_high: number | null;
    session_low: number | null;
    volatility_pct: number | null;
    funding_rate: number | null;
  } | null = null;

  if (assetType === "crypto") {
    try {
      const pair = mapSymbolToBinance(cleanSym);
      const interval = BINANCE_INTERVAL_MAP[timeframe.toUpperCase()] || "1h";
      const kRes = await fetch(
        `https://api.binance.com/api/v3/klines?symbol=${pair}&interval=${interval}&limit=60`,
        { signal: AbortSignal.timeout(4000) }
      );
      if (kRes.ok) {
        const klines = (await kRes.json()) as unknown[][];
        if (Array.isArray(klines) && klines.length >= 21) {
          const highs = klines.map((k) => Number(k[2]));
          const lows = klines.map((k) => Number(k[3]));
          const closes = klines.map((k) => Number(k[4]));
          const livePrice = closes[closes.length - 1];
          const atr = computeAtr14(highs, lows, closes);
          const ema = computeEma(closes, 20);
          let fundingRate: number | null = null;
          try {
            const fRes = await fetch(
              `https://fapi.binance.com/fapi/v1/premiumIndex?symbol=${pair}`,
              { signal: AbortSignal.timeout(3000) }
            );
            if (fRes.ok) {
              const fData = (await fRes.json()) as Record<string, unknown>;
              if (fData.lastFundingRate !== undefined) {
                fundingRate =
                  Math.round(Number(fData.lastFundingRate) * 100 * 10000) /
                  10000;
              }
            }
          } catch {
            // ignore optional funding error
          }
          ohlcv = {
            source: `binance:${pair}`,
            live_price: livePrice,
            atr_14: atr,
            ema_20: ema,
            session_high: Math.max(...highs.slice(-24)),
            session_low: Math.min(...lows.slice(-24)),
            volatility_pct:
              atr && livePrice
                ? Math.round((atr / livePrice) * 100 * 1000) / 1000
                : null,
            funding_rate: fundingRate,
          };
        }
      }
    } catch {
      // fall through to Yahoo
    }
  }

  if (!ohlcv) {
    try {
      const ticker = mapSymbolToYahoo(assetType, cleanSym);
      const [interval, range] =
        YAHOO_INTERVAL_MAP[timeframe.toUpperCase()] || ["60m", "1mo"];
      const yRes = await fetch(
        `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(
          ticker
        )}?interval=${interval}&range=${range}`,
        {
          headers: { "User-Agent": "ChartSense/1.0" },
          signal: AbortSignal.timeout(4000),
        }
      );
      if (yRes.ok) {
        const payload = (await yRes.json()) as Record<string, unknown>;
        const chart = payload.chart as Record<string, unknown> | undefined;
        const results = (chart?.result as Array<Record<string, unknown>>) || [];
        const first = results[0];
        if (first) {
          const meta = (first.meta as Record<string, unknown>) || {};
          const indicators =
            (first.indicators as Record<string, unknown>) || {};
          const quotes =
            (indicators.quote as Array<Record<string, unknown>>) || [];
          const q = quotes[0] || {};
          const rawH = (q.high as Array<number | null>) || [];
          const rawL = (q.low as Array<number | null>) || [];
          const rawC = (q.close as Array<number | null>) || [];
          const highs: number[] = [];
          const lows: number[] = [];
          const closes: number[] = [];
          for (let i = 0; i < rawC.length; i++) {
            if (rawH[i] != null && rawL[i] != null && rawC[i] != null) {
              highs.push(Number(rawH[i]));
              lows.push(Number(rawL[i]));
              closes.push(Number(rawC[i]));
            }
          }
          if (closes.length > 0) {
            const livePrice = Number(
              meta.regularMarketPrice ?? closes[closes.length - 1]
            );
            const atr = computeAtr14(highs, lows, closes);
            const ema = computeEma(closes, 20);
            ohlcv = {
              source: `yahoo:${ticker}`,
              live_price: livePrice,
              atr_14: atr,
              ema_20: ema,
              session_high: Math.max(...highs.slice(-24)),
              session_low: Math.min(...lows.slice(-24)),
              volatility_pct:
                atr && livePrice
                  ? Math.round((atr / livePrice) * 100 * 1000) / 1000
                  : null,
              funding_rate: null,
            };
          }
        }
      }
    } catch {
      // fail-soft
    }
  }

  let upcoming: NewsEvent[] = [];
  let imminent = false;
  try {
    const nRes = await fetch(
      "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
      { signal: AbortSignal.timeout(4000) }
    );
    if (nRes.ok) {
      const events = (await nRes.json()) as Array<Record<string, unknown>>;
      if (Array.isArray(events)) {
        const filtered = filterRelevantNews(events, assetType, cleanSym);
        upcoming = filtered.upcoming;
        imminent = filtered.imminent;
      }
    }
  } catch {
    // fail-soft
  }

  return {
    symbol: cleanSym,
    asset_type: assetType,
    timeframe,
    source: ohlcv ? ohlcv.source : "unavailable",
    live_price: ohlcv ? ohlcv.live_price : null,
    bid: null,
    ask: null,
    spread_pips: null,
    atr_14: ohlcv?.atr_14 ?? null,
    ema_20: ohlcv?.ema_20 ?? null,
    session_high: ohlcv?.session_high ?? null,
    session_low: ohlcv?.session_low ?? null,
    volatility_pct: ohlcv?.volatility_pct ?? null,
    funding_rate: ohlcv?.funding_rate ?? null,
    upcoming_news: upcoming,
    high_impact_imminent: imminent,
    fetched_at: nowIso,
    error: ohlcv
      ? null
      : "Live price feed unreachable; screenshot-only guardrails remain active.",
  };
}
