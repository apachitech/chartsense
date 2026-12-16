# Getting & Configuring a Gemini API Key for ChartSense

ChartSense uses Google's **Gemini Vision API** (`google-genai`) to read chart screenshots and produce structured trade plans. Follow the steps below to get a free-tier or billed API key and connect it to ChartSense.

---

## 1. Create Your Gemini API Key

1. Open [Google AI Studio — API Keys](https://aistudio.google.com/apikey) and sign in with your Google account.
2. Click **Create API key**.
3. Select an existing Google Cloud project or choose **Create API key in new project**.
4. Copy the generated key (it typically starts with `AIza...`).

> **Security reminder:** Treat your API key like a password. Never commit it to Git or share it publicly.

---

## 2. Add the Key to ChartSense

You can configure the key through the **Settings UI** or the **`.env` file**.

### Option A — Via the ChartSense Settings UI (Fastest)

1. Open [http://localhost:5173](http://localhost:5173) in your browser.
2. Click the **Settings** tab in the top navigation bar.
3. Ensure **Vision Provider** is set to `Gemini Vision API (live)`.
4. Paste your key into **Gemini API Key**.
5. Click **Save Settings**.

The key is saved locally in ChartSense's SQLite database (`backend/data/chartsense.db`, which is gitignored) and takes effect immediately without restarting the backend. You can clear the stored override anytime using the **Clear** button.

### Option B — Via the `.env` File

1. In the repository root, copy `.env.example` to `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
   *(macOS/Linux: `cp .env.example .env`)*
2. Open `.env` and fill in your key:
   ```env
   GEMINI_API_KEY=AIza...your_actual_key_here
   GEMINI_MODEL=gemini-3.5-flash-lite
   VISION_PROVIDER=gemini
   ```
3. Restart the backend (`uvicorn`) so it loads the updated `.env`.

---

## 3. Model & Offline Demo Options

- **`gemini-3.5-flash-lite`** *(default)*: Fast, cost-effective vision model suitable for single and multi-timeframe chart analysis.
- **`gemini-3.5-flash` / higher-reasoning Gemini models**: Optional alternative if you want deeper chart interpretation (update **Gemini Model** in Settings or `GEMINI_MODEL` in `.env`).
- **Offline Mock Mode (`mock`)**: If you want to test the UI, guardrails, sizing, and trade journal without calling Google's API, set **Vision Provider** to `Mock Provider (offline demo)` in Settings (or `VISION_PROVIDER=mock` in `.env`).

---

## 4. Security Best Practices

- `.env` and `backend/data/` are both excluded in `.gitignore` so secrets and local databases stay out of version control.
- The Settings endpoint masks active keys in API responses (`AIza...xxxx`).
- If a key is ever exposed, revoke/delete it immediately at [Google AI Studio — API Keys](https://aistudio.google.com/apikey) and generate a new one.

---

## 5. Troubleshooting

| Issue | Likely Cause | Fix |
| --- | --- | --- |
| `GEMINI_API_KEY is missing` | Placeholder or empty key | Save your real key in **Settings** or `.env` (and restart backend if editing `.env`), or switch to `mock`. |
| `401` / `403` / `API_KEY_INVALID` | Typo, extra spaces, or revoked key | Re-copy the key from Google AI Studio and save again. |
| `429` / Quota / Rate limit exceeded | Free-tier requests-per-minute or daily limit reached | Wait briefly and retry, switch to `gemini-3.5-flash-lite`, or enable billing in Google AI Studio. |
| Multi-timeframe error or timeout | Very large images | Use standard PNG/JPG screenshots under 10 MB each. |
