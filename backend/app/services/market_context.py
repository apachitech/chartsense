"""Live market context fetcher covering all 5 asset classes (price, ATR, EMA, funding, news)."""

import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.schemas import AssetType, MarketContextData, NewsEvent
from app.services.deriv import is_deriv_synthetic

_NEWS_CACHE: dict[str, Any] = {"expires_at": 0.0, "events": []}
_NEWS_TTL_SECONDS = 900.0  # 15 minutes

YAHOO_INDEX_MAP = {
    "US100": "^NDX",
    "NAS100": "^NDX",
    "NDX": "^NDX",
    "SPX500": "^GSPC",
    "SPX": "^GSPC",
    "US500": "^GSPC",
    "US30": "^DJI",
    "DJI": "^DJI",
    "DAX40": "^GDAXI",
    "GER40": "^GDAXI",
    "UK100": "^FTSE",
}

YAHOO_COMMODITY_MAP = {
    "XAUUSD": "GC=F",
    "GOLD": "GC=F",
    "XAGUSD": "SI=F",
    "SILVER": "SI=F",
    "USOIL": "CL=F",
    "WTI": "CL=F",
    "UKOIL": "BZ=F",
    "BRENT": "BZ=F",
    "NATGAS": "NG=F",
}

YAHOO_INTERVAL_MAP = {
    "1M": ("1m", "1d"),
    "5M": ("5m", "5d"),
    "15M": ("15m", "5d"),
    "30M": ("30m", "5d"),
    "1H": ("60m", "1mo"),
    "4H": ("60m", "1mo"),  # Yahoo v8 lacks 4h directly; 60m provides recent intraday bars
    "1D": ("1d", "6mo"),
    "1W": ("1wk", "2y"),
}

BINANCE_INTERVAL_MAP = {
    "1M": "1m",
    "5M": "5m",
    "15M": "15m",
    "30M": "30m",
    "1H": "1h",
    "4H": "4h",
    "1D": "1d",
    "1W": "1w",
}


def map_symbol_to_yahoo(asset_type: AssetType, symbol: str) -> str:
    clean = "".join(ch for ch in symbol.upper() if ch.isalnum() or ch in "^-.")
    if asset_type == "forex":
        base = clean.replace("=X", "")
        return f"{base}=X"
    if asset_type == "crypto":
        if clean.endswith("USDT"):
            return f"{clean[:-4]}-USD"
        if clean.endswith("USD") and "-" not in clean:
            return f"{clean[:-3]}-USD"
        return clean
    if asset_type == "indices":
        return YAHOO_INDEX_MAP.get(clean, clean)
    if asset_type == "commodities":
        return YAHOO_COMMODITY_MAP.get(clean, clean)
    return clean


def map_symbol_to_binance(symbol: str) -> str:
    clean = "".join(ch for ch in symbol.upper() if ch.isalnum())
    if clean.endswith("USDT") or clean.endswith("USDC") or clean.endswith("BUSD"):
        return clean
    if clean.endswith("USD"):
        return f"{clean[:-3]}USDT"
    return f"{clean}USDT"


def compute_atr_14(
    highs: list[float], lows: list[float], closes: list[float], period: int = 14
) -> float | None:
    n = min(len(highs), len(lows), len(closes))
    if n < period + 1:
        return None
    true_ranges: list[float] = []
    for i in range(1, n):
        h, l, prev_c = highs[i], lows[i], closes[i - 1]
        tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
        true_ranges.append(tr)
    recent = true_ranges[-period:]
    if len(recent) < period:
        return None
    return round(sum(recent) / period, 6)


def compute_ema(closes: list[float], period: int = 20) -> float | None:
    if len(closes) < period:
        return None
    k = 2.0 / (period + 1)
    ema = sum(closes[:period]) / period
    for price in closes[period:]:
        ema = price * k + ema * (1.0 - k)
    return round(ema, 6)


def filter_relevant_news(
    raw_events: list[dict[str, Any]],
    asset_type: AssetType,
    symbol: str,
    now_utc: datetime | None = None,
) -> tuple[list[NewsEvent], bool]:
    now = now_utc or datetime.now(timezone.utc)
    clean = "".join(ch for ch in symbol.upper() if ch.isalnum())
    currencies: set[str] = {"USD"}
    if asset_type == "forex" and len(clean) >= 6:
        currencies = {clean[:3], clean[3:6]}

    relevant: list[NewsEvent] = []
    imminent = False

    for ev in raw_events:
        impact = str(ev.get("impact", "")).strip()
        if impact.lower() not in {"high", "medium"}:
            continue
        country = str(ev.get("country", "")).strip().upper()
        if country not in currencies:
            continue
        date_str = str(ev.get("date", "")).strip()
        if not date_str:
            continue
        try:
            dt = datetime.fromisoformat(date_str)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            dt_utc = dt.astimezone(timezone.utc)
        except ValueError:
            continue

        minutes_until = int(round((dt_utc - now).total_seconds() / 60.0))
        if -15 <= minutes_until <= 24 * 60:
            relevant.append(
                NewsEvent(
                    title=str(ev.get("title", "Economic Event")),
                    currency=country,
                    impact=impact,
                    event_time=dt_utc.isoformat(),
                    minutes_until=minutes_until,
                )
            )
            if impact.lower() == "high" and -15 <= minutes_until <= 60:
                imminent = True

    relevant.sort(key=lambda e: e.minutes_until)
    return relevant[:6], imminent


async def _fetch_forex_factory_news(client: httpx.AsyncClient) -> list[dict[str, Any]]:
    now_ts = time.time()
    if now_ts < _NEWS_CACHE["expires_at"]:
        return _NEWS_CACHE["events"]
    try:
        resp = await client.get(
            "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
            timeout=4.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                _NEWS_CACHE["events"] = data
                _NEWS_CACHE["expires_at"] = now_ts + _NEWS_TTL_SECONDS
                return data
    except Exception:
        pass
    return _NEWS_CACHE["events"]


async def _fetch_binance_crypto(
    client: httpx.AsyncClient, symbol: str, timeframe: str
) -> dict[str, Any] | None:
    pair = map_symbol_to_binance(symbol)
    interval = BINANCE_INTERVAL_MAP.get(timeframe.upper(), "1h")
    try:
        k_resp = await client.get(
            "https://api.binance.com/api/v3/klines",
            params={"symbol": pair, "interval": interval, "limit": 60},
            timeout=4.0,
        )
        if k_resp.status_code != 200:
            return None
        klines = k_resp.json()
        if not isinstance(klines, list) or len(klines) < 21:
            return None

        highs = [float(k[2]) for k in klines]
        lows = [float(k[3]) for k in klines]
        closes = [float(k[4]) for k in klines]
        live_price = closes[-1]

        funding_rate: float | None = None
        try:
            f_resp = await client.get(
                "https://fapi.binance.com/fapi/v1/premiumIndex",
                params={"symbol": pair},
                timeout=3.0,
            )
            if f_resp.status_code == 200:
                f_data = f_resp.json()
                if "lastFundingRate" in f_data:
                    funding_rate = round(float(f_data["lastFundingRate"]) * 100, 4)
        except Exception:
            pass

        atr = compute_atr_14(highs, lows, closes)
        ema = compute_ema(closes, 20)
        vol_pct = round((atr / live_price) * 100, 3) if atr and live_price else None
        return {
            "source": f"binance:{pair}",
            "live_price": live_price,
            "atr_14": atr,
            "ema_20": ema,
            "session_high": max(highs[-24:]),
            "session_low": min(lows[-24:]),
            "volatility_pct": vol_pct,
            "funding_rate": funding_rate,
        }
    except Exception:
        return None


async def _fetch_yahoo_ohlcv(
    client: httpx.AsyncClient, asset_type: AssetType, symbol: str, timeframe: str
) -> dict[str, Any] | None:
    ticker = map_symbol_to_yahoo(asset_type, symbol)
    interval, range_str = YAHOO_INTERVAL_MAP.get(timeframe.upper(), ("60m", "1mo"))
    try:
        resp = await client.get(
            f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}",
            params={"interval": interval, "range": range_str},
            headers={"User-Agent": "ChartSense/1.0"},
            timeout=4.0,
        )
        if resp.status_code != 200:
            return None
        payload = resp.json()
        result = (payload.get("chart", {}).get("result") or [None])[0]
        if not result:
            return None

        meta = result.get("meta", {})
        quote = (result.get("indicators", {}).get("quote") or [{}])[0]
        raw_h = quote.get("high") or []
        raw_l = quote.get("low") or []
        raw_c = quote.get("close") or []

        highs: list[float] = []
        lows: list[float] = []
        closes: list[float] = []
        for h, l, c in zip(raw_h, raw_l, raw_c):
            if h is not None and l is not None and c is not None:
                highs.append(float(h))
                lows.append(float(l))
                closes.append(float(c))

        if not closes:
            return None

        live_price = float(meta.get("regularMarketPrice") or closes[-1])
        atr = compute_atr_14(highs, lows, closes)
        ema = compute_ema(closes, 20)
        vol_pct = round((atr / live_price) * 100, 3) if atr and live_price else None
        return {
            "source": f"yahoo:{ticker}",
            "live_price": live_price,
            "atr_14": atr,
            "ema_20": ema,
            "session_high": max(highs[-24:]) if highs else None,
            "session_low": min(lows[-24:]) if lows else None,
            "volatility_pct": vol_pct,
            "funding_rate": None,
        }
    except Exception:
        return None


async def fetch_market_context(
    asset_type: AssetType,
    symbol: str,
    timeframe: str,
    broker: Any = None,
) -> MarketContextData:
    """Fetch live price, ATR(14), EMA(20), spread/funding, and relevant economic calendar events."""
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_sym = symbol.strip() if is_deriv_synthetic(symbol) else symbol.upper().strip()
    is_synthetic = is_deriv_synthetic(clean_sym)

    bid: float | None = None
    ask: float | None = None
    spread_pips: float | None = None
    source_parts: list[str] = []
    ohlcv: dict[str, Any] | None = None

    # 1. Live broker quote & MT5-native OHLCV (supports Deriv Synthetics & Financial)
    if broker is not None:
        try:
            status = broker.get_status()
            if status.connected and status.account_mode != "SIMULATED":
                quote = broker.get_quote(clean_sym)
                bid = quote.bid
                ask = quote.ask
                pip_factor = 0.01 if "JPY" in clean_sym.upper() else 0.0001
                if asset_type == "forex":
                    spread_pips = round((ask - bid) / pip_factor, 2)
                else:
                    spread_pips = round(ask - bid, 4)
                source_parts.append(f"mt5:{quote.broker_symbol}")

                bars = broker.get_ohlcv(clean_sym, timeframe, 60)
                if bars is not None:
                    highs, lows, closes = bars
                    live_px = round((bid + ask) / 2.0, 6)
                    atr = compute_atr_14(highs, lows, closes)
                    ema = compute_ema(closes, 20)
                    vol_pct = round((atr / live_px) * 100, 3) if atr and live_px else None
                    ohlcv = {
                        "source": f"mt5-bars:{quote.broker_symbol}",
                        "live_price": live_px,
                        "atr_14": atr,
                        "ema_20": ema,
                        "session_high": max(highs[-24:]) if highs else None,
                        "session_low": min(lows[-24:]) if lows else None,
                        "volatility_pct": vol_pct,
                        "funding_rate": None,
                    }
        except Exception:
            pass

    news_raw: list[dict[str, Any]] = []

    async with httpx.AsyncClient() as client:
        if ohlcv is None and not is_synthetic:
            if asset_type == "crypto":
                ohlcv = await _fetch_binance_crypto(client, clean_sym, timeframe)
            if ohlcv is None:
                ohlcv = await _fetch_yahoo_ohlcv(client, asset_type, clean_sym, timeframe)
        if not is_synthetic:
            news_raw = await _fetch_forex_factory_news(client)

    if is_synthetic:
        upcoming_news: list[NewsEvent] = []
        high_impact_imminent = False
    else:
        upcoming_news, high_impact_imminent = filter_relevant_news(
            news_raw, asset_type, clean_sym
        )

    if ohlcv:
        source_parts.append(ohlcv["source"])

    live_price = None
    if bid is not None and ask is not None:
        live_price = round((bid + ask) / 2.0, 6)
    elif ohlcv:
        live_price = ohlcv["live_price"]

    if not source_parts and live_price is None:
        return MarketContextData(
            symbol=clean_sym,
            asset_type=asset_type,
            timeframe=timeframe,
            source="unavailable",
            upcoming_news=upcoming_news,
            high_impact_imminent=high_impact_imminent,
            fetched_at=now_iso,
            error="Live price feed unreachable; screenshot-only guardrails remain active.",
        )

    return MarketContextData(
        symbol=clean_sym,
        asset_type=asset_type,
        timeframe=timeframe,
        source=" + ".join(source_parts) if source_parts else "news-only",
        live_price=live_price,
        bid=bid,
        ask=ask,
        spread_pips=spread_pips,
        atr_14=ohlcv.get("atr_14") if ohlcv else None,
        ema_20=ohlcv.get("ema_20") if ohlcv else None,
        session_high=ohlcv.get("session_high") if ohlcv else None,
        session_low=ohlcv.get("session_low") if ohlcv else None,
        volatility_pct=ohlcv.get("volatility_pct") if ohlcv else None,
        funding_rate=ohlcv.get("funding_rate") if ohlcv else None,
        upcoming_news=upcoming_news,
        high_impact_imminent=high_impact_imminent,
        fetched_at=now_iso,
    )
