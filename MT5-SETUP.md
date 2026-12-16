# MetaTrader 5 (MT5) & Live Market Context Setup

ChartSense connects to **Live Market Context** (real-time prices, `ATR(14)`, `EMA(20)`, crypto funding rates, and high-impact economic news across all 5 asset classes) and supports **MetaTrader 5 (MT5)** execution with strict server-side safety guardrails.

---

## 1. Two MT5 Modes

1. **Simulated MT5 Demo (`BROKER_PROVIDER=simulated`, default)**
   - Works immediately on any machine without installing MetaTrader 5.
   - Simulates a `$10,000` Demo balance, live quotes, open positions, and execution audit logs.
2. **Windows MT5 Terminal (`BROKER_PROVIDER=mt5`)**
   - Connects directly to your running Windows MetaTrader 5 terminal via the official `MetaTrader5` Python package.
   - Works with your currently logged-in MT5 terminal automatically, or via `MT5_LOGIN`, `MT5_PASSWORD`, and `MT5_SERVER` in `.env`.

You can switch between **Simulated MT5 Demo** and **Windows MT5 Terminal** anytime in the **Broker / MT5** or **Settings** tab.

---

## 2. Connecting Your Windows MT5 Demo Account

1. Install and open MetaTrader 5 on Windows (for Deriv, download the **Deriv MT5** terminal and log into your `Deriv-Demo` or `Deriv-Server` account).
2. Enable **Tools → Options → Expert Advisors → Allow algorithmic trading** if your broker requires API order permission.
3. Ensure the symbols you trade (e.g., `EURUSD`, `XAUUSD`, `Volatility 75 Index`, `Boom 1000 Index`, `Step Index`) are visible in MT5's **Market Watch**.
4. In ChartSense **Settings** (or `.env`), set **MT5 Broker Provider** to `Windows MT5 Terminal`.
5. Open the **Broker / MT5** tab in ChartSense to confirm your account mode shows **DEMO** and your Balance / Equity appear.

### Deriv MT5 Specific Features Built In
- **Case-Insensitive Deriv Symbol Resolution & Shorthand:** Accepts exact names (`Volatility 75 Index`, `Volatility 100 (1s) Index`, `Boom 1000 Index`, `Step Index`) or aliases (`V75`, `V100`, `BOOM1000`, `STEP`).
- **Automatic Filling Mode (`FOK` / `IOC`):** Reads MT5's `filling_mode` bitmask automatically so Deriv orders don't fail with `retcode=10030`.
- **Exact Tick Sizing:** Uses Deriv's `trade_tick_value`, `trade_tick_size`, and `volume_step` (e.g., `0.001` on V75, `0.20` on Boom/Crash) and warns if your risk budget is smaller than the broker's `volume_min`.
- **MT5-Native Candles & Smart News Filter:** Computes real `ATR(14)` & `EMA(20)` directly from MT5 bars on Synthetic Indices, skips USD macro news alerts on 24/7 Synthetics, and flags Boom/Crash spike-slippage risk.

*(Note: Because `MetaTrader5` communicates over Windows IPC with the MT5 desktop terminal, MT5 integration runs via the local Windows FastAPI backend. If you deploy the frontend on Vercel/Netlify with Supabase, keep the local Windows backend running and optionally set `VITE_MT5_BRIDGE_URL` if you expose it securely.)*

---

## 3. Built-In Execution Safety Guardrails

Every order sent through `/api/broker/execute` passes through `backend/app/services/execution_guard.py`:

| Guardrail | Default | Purpose |
| --- | --- | --- |
| **Demo-Only Lock** | `MT5_ALLOW_LIVE=false` | Blocks any `LIVE` real-money MT5 account (`403 Forbidden`) unless explicitly overridden in `.env`. |
| **Human Confirmation** | `confirmed_by_user=true` | Requires reviewing the Order Ticket Modal and ticking the confirmation checkbox. No auto-firing on chart upload. |
| **Mandatory Stop Loss** | Required & side-checked | Every order must include a valid SL on the right side of Entry. `WAIT` signals cannot be executed. |
| **Max Risk Cap** | `MAX_RISK_PERCENT_CAP=2.0` | Rejects orders exceeding 2% risk per trade. |
| **Max Open Positions** | `MAX_OPEN_POSITIONS=3` | Prevents over-leveraging or stacking positions. |
| **Daily Loss Breaker** | `MAX_DAILY_LOSS_PERCENT=3.0` | Halts new orders if daily realized + floating loss reaches 3% of balance. |
| **Slippage Guard** | `MAX_EXECUTION_SLIPPAGE_PCT=0.5` | Rejects market orders if the live broker quote drifted >0.5% from planned entry. |
| **Chart Price Check** | `MAX_CHART_PRICE_DEVIATION_PCT=3.0` | Downgrades `BUY`/`SELL` analysis to `WAIT` if the screenshot price differs >3% from live market price. |
| **Idempotency & Audit** | Unique `idempotency_key` | Prevents duplicate order submissions and logs every filled or rejected attempt in SQLite (`execution_orders`). |
