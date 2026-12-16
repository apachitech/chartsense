# ChartSense

AI-powered chart screenshot analyzer that returns a structured, guardrail-validated paper-trading plan (`BUY` / `SELL` / `WAIT`, entry, stop loss, take profits, R:R, asset-aware position sizing, and reasoning).

> **Disclaimer:** ChartSense is for **educational and paper-trading purposes only**. It is **not financial advice**. Image-based chart analysis can misread prices, axes, or market context. No live broker or order execution is implemented.

---

## Key Features
- **Single & Multi-Timeframe Analysis:** Upload, drag-and-drop, or paste (`Ctrl+V`) 1 chart or 2–3 charts (e.g., `4H` + `1H` + `15M`) for top-down confluence.
- **Swappable Vision Provider:** Powered by the **Gemini API** (`google-genai`) behind an abstract `VisionProvider` interface (`backend/app/providers/base.py`), plus an offline `mock` provider for deterministic testing and demos.
- **Deterministic Reliability Guardrails:**
  - Enforces readable price axis (returns `WAIT` with warning if cropped/unreadable).
  - Post-validates `BUY` (`SL < Entry < TP1 < TP2`) and `SELL` (`TP2 < TP1 < Entry < SL`) side constraints.
  - Recomputes `risk_reward` in Python and downgrades to `WAIT` if below `min_rr` (default `1:1.5`).
  - Structure and/or ATR stop placement guidance; never invents invisible indicators.
- **Asset-Aware Position Sizing:**
  - **Forex:** Expresses SL/TP in both price and pips, computes pip value and lots.
  - **Crypto:** Accounts for volatility and computes coin sizing + leverage/notional warnings.
  - **Stocks / Indices / Commodities:** Computes whole shares/contracts and notional exposure.
- **Annotated Chart Overlay:** Displays Entry, SL, TP1/TP2, and S/R levels directly over the uploaded chart with quick axis alignment sliders.
- **SQLite Trade Journal:** Automatically persists every analysis (image, JSON, timestamp) and lets you log actual outcomes (`WIN`, `LOSS`, `BREAKEVEN`, `SKIPPED`) to track win rate and average R.

---

## Project Structure
```text
Forex-signal/
├── .env.example
├── prompts/
│   └── analysis_prompt.txt       # Editable prompt template
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── database.py
│   │   ├── models.py
│   │   ├── schemas.py
│   │   ├── providers/            # VisionProvider interface, Gemini, Mock
│   │   ├── services/             # Prompt builder, validator, sizing, analyzer
│   │   └── routers/              # /api/analyze, /api/journal, /api/settings
│   └── tests/
│       ├── generate_samples.py   # Generates 3 sample chart PNGs
│       ├── samples/              # 3 test charts (uptrend, downtrend, cropped)
│       ├── test_validator.py
│       ├── test_sizing.py
│       └── test_samples.py
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── api/client.js
│       ├── components/
│       └── pages/
├── supabase/
│   ├── config.toml
│   ├── migrations/               # Postgres tables, RLS policies, Storage bucket
│   ├── functions/analyze/        # Serverless Deno Edge Function
│   └── tests/guardrails.test.ts  # TypeScript unit tests
├── GEMINI-API-KEY.md
└── SUPABASE-DEPLOY.md
```

---

## Setup & Running Locally

### 1. Environment Variables
Copy `.env.example` to `.env` in the repository root and set your Gemini API key:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:
```env
GEMINI_API_KEY=your_real_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
VISION_PROVIDER=gemini
DEFAULT_RISK_PERCENT=1.0
DEFAULT_MIN_RR=1.5
DEFAULT_TIMEFRAME=1H
DEFAULT_ACCOUNT_SIZE=10000
```
*(To test offline without an API key, set `VISION_PROVIDER=mock` in `.env` or in the Settings UI.)*

### 2. Backend Setup (FastAPI)

**Windows PowerShell:**
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

**macOS / Linux:**
```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt
cd backend
./.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Frontend Setup (React + Tailwind)

**Windows PowerShell** *(use `npm.cmd` if script execution policy blocks `npm.ps1`)*:
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

**macOS / Linux:**
```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) in your browser.

---

## Tuning the Analysis Prompt
Edit `prompts/analysis_prompt.txt` directly to customize rules, stop-placement instructions, or tone. Placeholders (`{{asset_type}}`, `{{symbol}}`, `{{timeframe}}`, `{{account_size}}`, `{{risk_percent}}`, `{{min_rr}}`) are populated automatically at runtime (for Supabase serverless mode, keep `supabase/functions/_shared/prompt.ts` in sync).

---

## Deploying Serverless (Supabase + Static Frontend)
See [SUPABASE-DEPLOY.md](SUPABASE-DEPLOY.md) for deploying the Postgres schema, private `chart-uploads` Storage bucket, `analyze` Edge Function, and static React frontend (Vercel / Netlify / Cloudflare Pages). For obtaining and configuring your API key, see [GEMINI-API-KEY.md](GEMINI-API-KEY.md).

---

## Running Tests & Sample Chart Verification

```powershell
# Generate the 3 sample chart images in backend/tests/samples/
backend\.venv\Scripts\python.exe backend\tests\generate_samples.py

# Run Python unit tests + 3 sample chart image tests
backend\.venv\Scripts\python.exe -m pytest backend\tests -v

# Run TypeScript Edge Function guardrail & sizing tests
node --test supabase\tests\guardrails.test.ts
```

### Included Sample Chart Images (`backend/tests/samples/`)
1. `sample_1_eurusd_uptrend_1h.png` — Clean `EURUSD` 1H bullish pullback to 20 EMA & support with visible price axis and RSI(14) -> expects `BUY` (`SL < Entry < TP1 < TP2`), R:R >= 1.5, pip distances & FX lot sizing.
2. `sample_2_btcusdt_downtrend_4h.png` — `BTCUSDT` 4H lower-high rejection below resistance with visible price axis and ATR(14) -> expects `SELL` (`TP2 < TP1 < Entry < SL`), wider crypto stop, coin sizing.
3. `sample_3_cropped_axis_aapl.png` — `AAPL` 15M chart with cropped/missing price axis -> expects `WAIT` with an unreadable-axis guardrail warning.
