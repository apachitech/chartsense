"""Deterministic mock vision provider for offline development, demos, and automated tests."""

import io
from PIL import Image

from app.providers.base import ChartImageInput, VisionProvider


class MockVisionProvider(VisionProvider):
    name = "mock"

    async def analyze_charts(
        self,
        images: list[ChartImageInput],
        prompt: str,
        context: dict | None = None,
    ) -> dict:
        ctx = context or {}
        symbol = str(ctx.get("symbol", "")).upper()
        asset_type = str(ctx.get("asset_type", "forex")).lower()
        timeframes = ctx.get("timeframes") or [img.timeframe for img in images]
        filenames = " ".join(img.filename.lower() for img in images)

        # Inspect primary image dimensions / right-edge variance to help detect cropped axes
        primary = images[0]
        with Image.open(io.BytesIO(primary.data)) as im:
            width, height = im.size
            rgb = im.convert("RGB")
            strip_x0 = max(0, width - 75)
            bright_pixels = 0
            for x in range(strip_x0, width, 2):
                for y in range(40, max(41, height - 40), 4):
                    r, g, b = rgb.getpixel((x, y))
                    if max(r, g, b) > 155 and min(r, g, b) > 120:
                        bright_pixels += 1

        if "cropped" in filenames or "no_axis" in filenames or (width >= 400 and bright_pixels < 8):
            return {
                "chart_readable": False,
                "signal": "WAIT",
                "confidence": 15,
                "trend": "range",
                "current_price": None,
                "entry": None,
                "entry_type": None,
                "stop_loss": None,
                "stop_method": None,
                "take_profit": [],
                "risk_reward": None,
                "pips": None,
                "key_levels": {"support": [], "resistance": []},
                "patterns_detected": [],
                "indicators_read": {},
                "reasoning": (
                    "The right-hand price axis is cropped or unreadable, so at least 3 price labels cannot be verified. "
                    "Without a legible scale, exact current price, support/resistance levels, and risk parameters cannot be determined."
                ),
                "invalidation": "Upload an uncropped screenshot with a legible price axis.",
                "warnings": [
                    "Price axis is cropped or unreadable; returning WAIT instead of estimating prices."
                ],
            }

        mtf_note = (
            f" Multi-timeframe alignment reviewed across {', '.join(timeframes)}."
            if len(timeframes) > 1
            else ""
        )

        if "BTC" in symbol or "btcusdt" in filenames or "downtrend" in filenames or asset_type == "crypto":
            return {
                "chart_readable": True,
                "signal": "SELL",
                "confidence": 79,
                "trend": "downtrend",
                "current_price": 63750.0,
                "entry": 63800.0,
                "entry_type": "limit_retest",
                "stop_loss": 65200.0,
                "stop_method": "both",
                "take_profit": [61000.0, 59200.0],
                "risk_reward": 2.0,
                "pips": None,
                "key_levels": {
                    "support": [61000.0, 59200.0],
                    "resistance": [64500.0, 66200.0],
                },
                "patterns_detected": ["Lower-High Breakdown", "Bearish Retest"],
                "indicators_read": {
                    "EMA 20": "roughly 64450, falling above price",
                    "ATR(14)": "1120",
                },
                "reasoning": (
                    "Price is printing lower highs and lower lows below the falling EMA 20 near 64,450 after rejecting 64,500 resistance. "
                    "A limit retest entry near 63,800 keeps the stop loss at 65,200 using both swing structure and ATR(14) (~1,120) "
                    "to account for elevated crypto volatility. TP1 targets the 61,000 support zone for a 1:2.0 risk-reward ratio."
                    + mtf_note
                ),
                "invalidation": "A decisive 4H candle close above the 65,200 lower-high invalidates the bearish setup.",
                "warnings": [
                    "Crypto volatility is elevated; avoid tightening stop inside 1x ATR.",
                    "Upcoming macro or exchange-specific catalysts are not visible on the chart.",
                ],
            }

        if asset_type == "stocks" or "AAPL" in symbol:
            return {
                "chart_readable": True,
                "signal": "BUY",
                "confidence": 74,
                "trend": "uptrend",
                "current_price": 224.40,
                "entry": 224.50,
                "entry_type": "market",
                "stop_loss": 220.50,
                "stop_method": "structure",
                "take_profit": [232.50, 236.50],
                "risk_reward": 2.0,
                "pips": None,
                "key_levels": {"support": [220.80, 217.50], "resistance": [232.50, 237.00]},
                "patterns_detected": ["Higher Low Pullback"],
                "indicators_read": {"EMA 20": "222.90, rising", "Volume": "Increasing on bounce"},
                "reasoning": (
                    "The stock is trending higher with higher lows holding above a rising EMA 20 at 222.90 and supportive volume. "
                    "Stop loss is placed via structure below the 220.80 swing low at 220.50, targeting opposing resistance at 232.50 and 236.50."
                    + mtf_note
                ),
                "invalidation": "A close below the 220.50 swing low invalidates the bullish continuation.",
                "warnings": ["Check earnings dates or overnight gap risk before taking a paper entry."],
            }

        if asset_type == "indices" or "US100" in symbol or "SPX" in symbol:
            return {
                "chart_readable": True,
                "signal": "BUY",
                "confidence": 72,
                "trend": "uptrend",
                "current_price": 20445.0,
                "entry": 20450.0,
                "entry_type": "breakout",
                "stop_loss": 20310.0,
                "stop_method": "structure",
                "take_profit": [20730.0, 20900.0],
                "risk_reward": 2.0,
                "pips": None,
                "key_levels": {"support": [20320.0, 20150.0], "resistance": [20730.0, 20920.0]},
                "patterns_detected": ["Breakout and Retest"],
                "indicators_read": {"VWAP": "roughly 20410, price holding above"},
                "reasoning": (
                    "Index broke intraday resistance and held above VWAP near 20,410. Stop loss sits below the 20,320 "
                    "demand shelf via structure, with targets at 20,730 and 20,900."
                    + mtf_note
                ),
                "invalidation": "Acceptance back below 20,310 negates the breakout.",
                "warnings": ["Mind cash-session open volatility and scheduled macro releases."],
            }

        if asset_type == "commodities" or "XAU" in symbol:
            return {
                "chart_readable": True,
                "signal": "BUY",
                "confidence": 75,
                "trend": "uptrend",
                "current_price": 2641.5,
                "entry": 2642.0,
                "entry_type": "limit_retest",
                "stop_loss": 2624.0,
                "stop_method": "structure",
                "take_profit": [2678.0, 2696.0],
                "risk_reward": 2.0,
                "pips": None,
                "key_levels": {"support": [2625.0, 2605.0], "resistance": [2678.0, 2700.0]},
                "patterns_detected": ["Ascending Channel Pullback"],
                "indicators_read": {"RSI(14)": "56.4, neutral-bullish"},
                "reasoning": (
                    "Price retested channel support cleanly with RSI(14) holding above 50. Stop loss uses structure below "
                    "the 2,625 swing low at 2,624, targeting 2,678 and 2,696."
                    + mtf_note
                ),
                "invalidation": "A break below 2,624 invalidates the ascending channel.",
                "warnings": ["Watch USD macro releases that frequently spike gold volatility."],
            }

        # Default Forex bullish pullback (matches sample_1_eurusd_uptrend_1h.png)
        return {
            "chart_readable": True,
            "signal": "BUY",
            "confidence": 81,
            "trend": "uptrend",
            "current_price": 1.0852,
            "entry": 1.0850,
            "entry_type": "market",
            "stop_loss": 1.0820,
            "stop_method": "structure",
            "take_profit": [1.0910, 1.0940],
            "risk_reward": 2.0,
            "pips": {"stop": 30.0, "tp1": 60.0},
            "key_levels": {
                "support": [1.0825, 1.0790],
                "resistance": [1.0910, 1.0945],
            },
            "patterns_detected": ["Higher Low Pullback"],
            "indicators_read": {
                "EMA 20": "1.0842, rising below price",
                "RSI(14)": "58.2, bullish momentum",
            },
            "reasoning": (
                "EURUSD shows an uptrend of higher highs and higher lows, pulling back cleanly to the rising EMA 20 (1.0842) "
                "and 1.0825 support with RSI(14) at 58.2 confirming momentum. Entry at 1.0850 with a structure-based stop loss "
                "below the 1.0825 swing low at 1.0820 risks 30 pips against a 60-pip TP1 at 1.0910 resistance (1:2.0 R:R)."
                + mtf_note
            ),
            "invalidation": "A 1H candle close below the 1.0820 swing low breaks bullish structure.",
            "warnings": [
                "Upcoming economic news releases are not visible on the chart.",
            ],
        }
