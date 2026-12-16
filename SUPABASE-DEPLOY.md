# Deploying ChartSense 100% Serverless on Supabase (Option B)

This guide runs ChartSense **without Render or any Python server**:
- **Supabase Postgres + Row-Level Security (RLS):** Stores your Trade Journal, paper-trade outcomes, and user settings securely per account.
- **Supabase Storage (`chart-uploads` private bucket):** Stores uploaded chart screenshots using short-lived signed URLs.
- **Supabase Auth:** Protects your app with email/password login so strangers cannot spend your Gemini API quota.
- **Supabase Edge Function (`analyze`):** Calls the Gemini Vision REST API, enforces deterministic `BUY` / `SELL` / `WAIT` + R:R guardrails, computes asset-aware position sizing, and writes to Postgres & Storage.
- **Static Frontend (`frontend/`):** Hosted free on **Vercel**, **Netlify**, or **Cloudflare Pages**.

*(Local development with FastAPI still works automatically whenever `VITE_SUPABASE_URL` is not set.)*

---

## Step 1 — Create a Supabase Project & Run the Migration

1. Create a free project at [supabase.com](https://supabase.com/dashboard).
2. Apply [20261216000001_init_chartsense.sql](file:///c:/Users/XPRISTO/Desktop/Forex-signal/supabase/migrations/20261216000001_init_chartsense.sql):
   - **Dashboard method (no CLI needed):** Open **SQL Editor → New query**, paste the contents of `supabase/migrations/20261216000001_init_chartsense.sql`, and click **Run**.
   - **Or via Supabase CLI:**
     ```powershell
     npx.cmd supabase login
     npx.cmd supabase link --project-ref YOUR_PROJECT_REF
     npx.cmd supabase db push
     ```

This creates `public.analyses`, `public.analysis_images`, `public.user_settings`, explicit `authenticated` / `service_role` table grants, strict RLS policies, and the private `chart-uploads` storage bucket.

---

## Step 2 — Set Your Gemini Secret & Deploy the `analyze` Edge Function

```powershell
# Set your Gemini API key as a Supabase Edge Function secret
npx.cmd supabase secrets set GEMINI_API_KEY=AIza...your_key_here

# Optional defaults:
npx.cmd supabase secrets set GEMINI_MODEL=gemini-2.5-flash VISION_PROVIDER=gemini DEFAULT_MIN_RR=1.5

# Deploy the Edge Function (ES256 JWT verification is enforced inside the function via auth.getUser(token))
npx.cmd supabase functions deploy analyze --no-verify-jwt
```

*(Note: Individual users can also save or override their own Gemini API key and default risk/R:R inside the **Settings** tab once signed in.)*

---

## Step 3 — Deploy the Frontend (Vercel, Netlify, or Cloudflare Pages)

In **Supabase Dashboard → Project Settings → API Keys**, copy:
- **Project URL** (`VITE_SUPABASE_URL`)
- **Publishable key** (`VITE_SUPABASE_PUBLISHABLE_KEY`, e.g. `sb_publishable_...` — legacy `VITE_SUPABASE_ANON_KEY` also works)

> **Security:** Never put your `SUPABASE_SECRET_KEY` (`sb_secret_...`) in `frontend/.env.local` or any frontend hosting environment variable.

### Vercel (or Netlify / Cloudflare Pages)
1. Import this repository and set **Root Directory** to `frontend`.
2. Build Command: `npm run build` · Output Directory: `dist`.
3. Add Environment Variables:
   - `VITE_SUPABASE_URL` = `https://YOUR_PROJECT_REF.supabase.co`
   - `VITE_SUPABASE_PUBLISHABLE_KEY` = `sb_publishable_your_key_here`
   - *(Optional)* `VITE_MT5_BRIDGE_URL` = `http://127.0.0.1:8000` (if pairing with your local Windows MT5 FastAPI backend)
4. Deploy! ([vercel.json](file:///c:/Users/XPRISTO/Desktop/Forex-signal/frontend/vercel.json) and [_redirects](file:///c:/Users/XPRISTO/Desktop/Forex-signal/frontend/public/_redirects) are already included.)

### Supabase Auth Redirect URL
In **Supabase Dashboard → Authentication → URL Configuration**, set **Site URL** to your deployed frontend URL (e.g. `https://chartsense.vercel.app`) and add it to **Redirect URLs**.

---

## Step 4 — Test Locally Against Your Supabase Backend

1. Copy `frontend/.env.example` to `frontend/.env.local` and fill in `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY` (and optionally `VITE_MT5_BRIDGE_URL`).
2. Run:
   ```powershell
   cd frontend
   npm.cmd run dev
   ```
3. Open `http://localhost:5173`, create an account on the Sign-In screen, upload a chart screenshot, and verify the **BUY / SELL / WAIT** verdict, annotated overlay, and Trade Journal persistence.

---

## Running TypeScript Guardrail Tests Locally

```powershell
node --test supabase/tests/guardrails.test.ts
```
