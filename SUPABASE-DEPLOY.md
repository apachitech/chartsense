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

> **Windows PowerShell note:** Always use `npx.cmd` (not `npx`) so PowerShell's script execution policy does not block it. Docker is **not** required to deploy to Supabase Cloud.
>
> **Prerequisite:** Have your Gemini API key ready (`AIza...`). See [GEMINI-API-KEY.md](GEMINI-API-KEY.md) if you still need to create one.

### Step 2.1 — Open PowerShell in Your Project Folder
```powershell
cd C:\Users\XPRISTO\Desktop\Forex-signal
```

### Step 2.2 — Sign In to the Supabase CLI
```powershell
npx.cmd supabase login
```
- If prompted `Ok to proceed? (y)`, type `y` and press **Enter**.
- Press **Enter** to open your browser, sign in to Supabase, and paste the verification code if requested.
- Expected output: `Finished supabase login.`

### Step 2.3 — Link This Folder to Your Supabase Project
Find your **Project Reference ID** in **Supabase Dashboard → Project Settings → General** (`YOUR_PROJECT_REF`), then run:
```powershell
npx.cmd supabase link --project-ref YOUR_PROJECT_REF
```
- Enter your Supabase **database password** if prompted.
- Expected output: `Finished supabase link.`

### Step 2.4 — Save Your Gemini API Key as a Supabase Secret
Replace `AIzaYOUR_REAL_KEY_HERE` with your actual Gemini API key:
```powershell
npx.cmd supabase secrets set GEMINI_API_KEY="AIzaYOUR_REAL_KEY_HERE" GEMINI_MODEL="gemini-3.5-flash-lite" VISION_PROVIDER="gemini" DEFAULT_MIN_RR="1.5"
```
Confirm the secrets are registered (prints names and hashes, never raw values):
```powershell
npx.cmd supabase secrets list
```
*(Alternative: you can add these same 4 secrets in **Supabase Dashboard → Edge Functions → Secrets**. Individual users can also save or override their own Gemini API key and default risk/R:R inside the **Settings** tab once signed in.)*

### Step 2.5 — Deploy the `analyze` Edge Function
```powershell
npx.cmd supabase functions deploy analyze --no-verify-jwt
```
- Bundles `supabase/functions/analyze/index.ts` together with all shared modules in `supabase/functions/_shared/`.
- **Why `--no-verify-jwt`?** Projects using asymmetric `ES256` JWTs can fail the legacy gateway check; authentication is still strictly enforced inside `supabase/functions/analyze/index.ts` via `supabase.auth.getUser(token)`.
- Expected output: `Deployed Functions on project YOUR_PROJECT_REF: analyze`

### Step 2.6 — Verify the Deployment & Grants
1. **Verify the Edge Function responds** (`200` instead of `404`):
   ```powershell
   Invoke-WebRequest -Method OPTIONS -Uri "https://YOUR_PROJECT_REF.supabase.co/functions/v1/analyze" | Select-Object StatusCode
   ```
2. **Confirm table grants on existing projects:** If your tables were created before the grant statements were added, run this in **Supabase Dashboard → SQL Editor → New query**:
   ```sql
   grant usage on schema public to authenticated, service_role;
   grant select, insert, update, delete on public.analyses, public.analysis_images, public.user_settings to authenticated, service_role;
   grant usage, select on all sequences in schema public to authenticated, service_role;
   ```
3. **End-to-end test:** Open `http://localhost:5173`, sign up or sign in, upload a chart screenshot, and click **Analyze Chart** to confirm a **BUY / SELL / WAIT** plan saves to Postgres & Storage.

### Quick Troubleshooting (Step 2)
- **`401 Authentication required`:** Sign out and sign back in on the frontend to refresh your session token.
- **`42501 permission denied for table analyses`:** Run the 3-line SQL `GRANT` block in Step 2.6 above.
- **`Gemini API key missing` / `502`:** Re-run `npx.cmd supabase secrets set GEMINI_API_KEY="AIza..."` or save your key in the **Settings** tab.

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
