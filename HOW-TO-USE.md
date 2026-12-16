# How to Use ChartSense Beside Your Real MT5 Account

ChartSense is designed to act as your **disciplined trading co-pilot, position-size calculator, and trade journal** alongside MetaTrader 5 (MT5).

> **Important:** Treat ChartSense as a structured second opinion — **never** as a blind auto-trading bot. Image-based AI analysis can misread a candle, wick, or symbol, and you are always responsible for checking spread, news, and margin in MT5 before placing real capital at risk.

---

## 1. Choose How to Run ChartSense Beside MT5

You have **three ways** to use ChartSense with MT5, from safest to most direct:

| Mode | `.env` / Settings Setup | How Orders Are Placed | Best For |
| --- | --- | --- | --- |
| **1. Co-Pilot Mode (Recommended First)** | `BROKER_PROVIDER=simulated` (or `mt5` with `MT5_ALLOW_LIVE=false`) | ChartSense analyzes & sizes the trade; **you enter the order manually in MT5** | Building trust, zero risk of accidental live API fills |
| **2. MT5 Demo Connected Mode** | `BROKER_PROVIDER=mt5`, `MT5_ALLOW_LIVE=false`, MT5 logged into a **Demo** account | **Sync MT5 Balance**, live MT5 spread check, and 1-click **Prepare MT5 Order...** on Demo | Testing real broker quotes, spreads, and order execution end to end |
| **3. Live MT5 Execution Mode** *(Advanced)* | `BROKER_PROVIDER=mt5`, `MT5_ALLOW_LIVE=true`, MT5 logged into your **Real** account | Human-confirmed **Order Ticket Modal** guarded by strict server-side circuit breakers | Experienced users only, **after logging 30+ profitable/consistent journal trades on Demo** |

**Why keep `MT5_ALLOW_LIVE=false` at first?**
When `MT5_ALLOW_LIVE=false` (the default), ChartSense can still **read** your MT5 terminal's live quotes, spreads, and balance if connected, while hard-blocking (`403`) any real-money execution so a misclick can never fire a live trade.

---

## 2. Initial Setup (5 Minutes)

1. **Configure `.env`** in the project root (copy from `.env.example` if you haven't already):
   - Add your `GEMINI_API_KEY` (see [GEMINI-API-KEY.md](GEMINI-API-KEY.md)).
   - Keep safety limits tight:
     ```env
     GEMINI_API_KEY=AIza...your_key
     VISION_PROVIDER=gemini
     DEFAULT_RISK_PERCENT=1.0
     DEFAULT_MIN_RR=1.5
     ENABLE_MARKET_CONTEXT=true
     BROKER_PROVIDER=mt5
     MT5_ALLOW_LIVE=false
     MAX_RISK_PERCENT_CAP=2.0
     MAX_OPEN_POSITIONS=3
     MAX_DAILY_LOSS_PERCENT=3.0
     MAX_EXECUTION_SLIPPAGE_PCT=0.5
     ```
2. **Start the local servers** (in two PowerShell windows from the repo root):
   - Backend:
     ```powershell
     cd backend
     .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
     ```
   - Frontend:
     ```powershell
     cd frontend
     npm.cmd run dev
     ```
3. **Open [http://localhost:5173](http://localhost:5173)** and check two tabs first:
   - **Settings:** Confirm `Vision Provider` = `Gemini Vision API (live)`, `Default Risk %` (`0.5`–`1.0%` recommended for real money), and `Minimum Risk : Reward` (`1.5` or `2.0`).
   - **Broker / MT5:** Make sure your Windows MT5 terminal is open and logged in (with **Tools → Options → Expert Advisors → Allow algorithmic trading** enabled if you plan to send Demo/Live orders). Click **Refresh** to verify **DEMO** (or **LIVE**), Balance, and Equity.

---

## 3. Your Step-by-Step Daily Trading Routine

### Step 1 — Capture a Clean Chart Screenshot from MT5 (or TradingView)
For accurate readings, make sure your screenshot includes:
- **The entire right-hand price axis** with at least 3–5 clearly readable price numbers.
- **At least 40–100 recent candles** (not zoomed all the way out into tiny lines, and not zoomed so far in that swing highs/lows are off-screen).
- **Only the indicators you actually trade with** (e.g., 20 EMA, RSI(14), ATR(14)). ChartSense only reads indicators visible in the image.

**Fastest workflow on Windows:**
1. Press **`Win + Shift + S`**, drag a box around your MT5 chart **including the right price scale**.
2. Click anywhere inside ChartSense's **Analyze** tab and press **`Ctrl + V`** — the screenshot pastes directly into the uploader.

**Using Multi-Timeframe Mode (Recommended for higher accuracy):**
1. Toggle **Multi-Timeframe (2–3)** in the uploader.
2. Paste up to 3 screenshots of the same symbol ordered top-down:
   - Slot `#1`: Higher timeframe for trend & major S/R (e.g., `4H` or `1D`)
   - Slot `#2`: Setup timeframe (e.g., `1H`)
   - Slot `#3`: Entry/trigger timeframe (e.g., `15M`)
3. Set each card's timeframe dropdown to match its chart.

---

### Step 2 — Confirm Context & Risk Parameters
On the right panel (**Trade Context & Risk Parameters**):
1. Select the **Asset Type** (`Forex`, `Crypto`, `Stocks`, `Indices`, or `Commodities`).
2. Verify the **Symbol** matches the chart (e.g., `EURUSD`, `XAUUSD`, `BTCUSDT`, `US100`).
3. Confirm your **Account Size (USD)** — if MT5 is connected, click **Sync MT5 Balance** to pull your live balance automatically.
4. Set **Risk Per Trade (%)** (e.g., `0.5%` or `1.0%`). ChartSense displays the exact dollar risk next to the input.
5. Keep **Live Market Context** checked so ChartSense verifies your screenshot against real-time prices, `ATR(14)`, `EMA(20)`, and upcoming news.
6. Click **Analyze Chart & Generate Trade Plan**.

---

### Step 3 — Read the Verdict & Guardrails First

When analysis completes, look at the **top Verdict Banner** before looking at anything else:

- **Amber `WAIT — Stand Aside (No Trade)`:**
  - **Respect it.** `WAIT` is a profitable decision when structure is unclear, timeframes conflict, R:R is below `min_rr`, or the price axis was unreadable.
  - Check **Guardrail Downgrade Applied** (if shown) and **Warnings** to see exactly why it refused the trade.
- **Green `BUY — Long Setup` or Red `SELL — Short Setup`:**
  - Check **Confidence** (`70%+` is stronger; `<50%` triggers a low-confidence warning).
  - Check **Live Market Context**:
    - Compare **Live Price** vs **Current Price** read from the chart (if your screenshot is stale or off by `>3%`, ChartSense automatically downgrades to `WAIT`).
    - Compare your **Stop Loss distance** against **Real ATR(14)** — on Forex or Crypto, avoid stops tighter than `1x ATR` or inside your broker's spread.
    - Check **High-Impact News `< 60m`** (CPI, NFP, FOMC, central bank rate decisions). If high-impact news is imminent, **do not enter before the release** even if the technical pattern looks clean.

---

### Step 4 — Verify Levels & Position Size

1. Inspect the **Annotated Chart Overlay** below the plan:
   - Confirm the **ENTRY** (cyan), **SL** (rose), and **TP1 / TP2** (emerald) lines sit logically at real swings/levels on your screenshot.
   - Use the **Align** button if your chart has extra top/bottom indicator panes so the overlay lines match your y-axis scale.
2. Read the **Reasoning** and **Invalidation Criteria**:
   - Does the stop loss sit beyond a real swing low/high or ATR buffer (not an arbitrary tight number)?
   - Does **TP1** sit *before* any major opposing support/resistance wall?
3. Check **Asset-Aware Position Sizing**:
   - **Forex:** Gives exact **lots** (e.g., `0.333 lots` = `33,300` units) plus **pips** for SL and TP1/TP2.
   - **Crypto / Commodities / Indices / Stocks:** Gives coins, contracts, or whole shares plus notional exposure (and warns if notional exceeds your account size, indicating leverage).

---

### Step 5 — Execute Safely (Manual in MT5 or via Order Ticket)

#### Option A — Manual Entry in Your Real MT5 Terminal *(Safest)*
1. Open the New Order window (`F9`) in MT5 for the symbol.
2. Check MT5's live **Bid/Ask spread** and make sure spread hasn't spiked.
3. Type the **Volume (lots)** from ChartSense's Position Sizing box (round to your broker's step, usually `0.01`).
4. Copy **Stop Loss** and **Take Profit (TP1)** directly into MT5.
5. Choose **Market Execution** (if `entry_type` is `market` and live price is near `entry`) or **Buy Limit / Sell Limit** (if `entry_type` is `limit_retest` waiting for a pullback).

#### Option B — Send via ChartSense's **Prepare MT5 Order...** Button
1. Click **Prepare MT5 Order...** in the top-right of a `BUY` or `SELL` Trade Plan card.
2. The **Order Ticket Modal** fetches a fresh live quote from MT5 (`Bid`, `Ask`, and **Drift vs Chart %**).
3. Review **Order Type** (`market` or `limit`), **Volume**, **Entry**, **Stop Loss** (required), and **Take Profit**.
4. Tick the confirmation checkbox and click **Confirm & Send Order**.
5. Before reaching MT5, ChartSense's backend ([execution_guard.py](backend/app/services/execution_guard.py)) enforces:
   - `MT5_ALLOW_LIVE` check (`403` block if LIVE account while locked)
   - Mandatory Stop Loss on the valid side of Entry
   - `MAX_RISK_PERCENT_CAP` (`2.0%` default)
   - `MAX_OPEN_POSITIONS` (`3` default)
   - `MAX_DAILY_LOSS_PERCENT` (`3.0%` daily drawdown circuit breaker)
   - `MAX_EXECUTION_SLIPPAGE_PCT` (`0.5%` max quote drift on market orders)
   - Idempotency key (prevents accidental double-clicks from placing two trades)

You can monitor open trades, close positions, and review every filled or rejected order in the **Broker / MT5** tab.

---

### Step 6 — Log Every Trade in the Trade Journal (Crucial!)
Every analysis is automatically saved in the **Trade Journal** tab. Once a trade closes (or if you skipped it):
1. Open **Trade Journal** and select the trade.
2. Set **Outcome** (`WIN`, `LOSS`, `BREAKEVEN`, or `SKIPPED`).
3. Enter your **Actual Exit Price** from MT5 — ChartSense automatically calculates your **Actual R-Multiple** (e.g., `+2.1R` or `-1.0R`).
4. Add a brief note (e.g., *"Entered late after London open, slipped 2 pips"* or *"Skipped due to NFP in 20m — good call"*).

Review your **Win Rate** and **Average Actual R** after every 20–30 trades to see which asset types, timeframes, and setups perform best for you.

---

## 4. Deriv MT5 Tips (Derived Synthetics & Financial)

If you trade on **Deriv MT5**:
- **Start on `Deriv-Demo`:** Create both a **Derived Demo** and **Financial Demo** account in Deriv, and keep `MT5_ALLOW_LIVE=false` while logging your first 20–30 trades in the Trade Journal.
- **Selecting Synthetic Symbols:** Under **Indices / Deriv**, click a preset like `Volatility 75 Index`, `Volatility 100 (1s) Index`, `Boom 1000 Index`, `Crash 1000 Index`, or `Step Index` (or type shorthand like `V75` — ChartSense resolves it case-insensitively).
- **Check Minimum Lot Warnings:** Deriv Synthetics have unique minimum lots (e.g., `0.001` on V75, `0.20` on Boom 1000). If your risk budget is smaller than `volume_min`, ChartSense warns you before you take an oversized minimum lot.
- **Boom & Crash Spike Slippage:** Stop Losses against a Boom/Crash spike can gap past your SL price. Keep risk extra small (`0.25%–0.5%`) on Boom/Crash.
- **News Filter Behavior:** USD economic news alerts (CPI, NFP, FOMC) are automatically ignored on 24/7 Synthetic Indices, while staying active for your Deriv Financial pairs (`EURUSD`, `XAUUSD`, `US100`, `BTCUSD`).

---

## 5. Common Mistakes & Troubleshooting

- **ChartSense keeps returning `WAIT`:**
  - Usually means the **price axis was cropped**, the setup's **R:R is below 1:1.5**, timeframes conflicted, or your screenshot price was **>3% away from live market price**. Capture the full chart with a clear price axis on the right.
- **MT5 says `Symbol not found in Market Watch`:**
  - Brokers often add suffixes (like `EURUSDm`, `EURUSD.a`, `BTCUSD`, or `USTEC`). ChartSense checks common suffixes automatically, but make sure the symbol is enabled in MT5 **Market Watch** (`Ctrl + U` → Show symbol).
- **Slippage guardrail rejected my market order:**
  - Price moved >`0.5%` between your screenshot and the live MT5 quote. Click **Refresh Quote**, re-verify the setup on the chart, or switch to a **Limit** order at your planned pullback level.
- **Remember weekend & rollover spreads:**
  - Even when technicals look clean, wide spreads right after New York close (`22:00 UTC`) or on Friday close can stop out tight intraday setups. Always glance at MT5's live spread in the **Order Ticket Modal** or MT5 Market Watch.

---

## Related Guides
- [GEMINI-API-KEY.md](GEMINI-API-KEY.md) — Getting & configuring your Gemini API key.
- [MT5-SETUP.md](MT5-SETUP.md) — Detailed Windows MT5 connection & guardrail reference.
- [SUPABASE-DEPLOY.md](SUPABASE-DEPLOY.md) — Deploying the serverless web UI + Postgres journal.
