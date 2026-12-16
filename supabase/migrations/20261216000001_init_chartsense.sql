-- ChartSense Supabase Schema (Postgres + RLS + Private Storage)
-- Educational paper-trading & chart analysis only.

create table if not exists public.analyses (
  id bigint generated always as identity primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  asset_type text not null check (asset_type in ('forex', 'crypto', 'stocks', 'indices', 'commodities')),
  symbol text not null,
  primary_timeframe text not null,
  timeframes jsonb not null default '[]'::jsonb,
  account_size double precision not null check (account_size > 0),
  risk_percent double precision not null check (risk_percent > 0 and risk_percent <= 25),
  min_rr double precision not null default 1.5,
  provider_name text not null default 'gemini',
  signal text not null check (signal in ('BUY', 'SELL', 'WAIT')),
  confidence integer not null check (confidence >= 0 and confidence <= 100),
  trend text not null check (trend in ('uptrend', 'downtrend', 'range')),
  raw_model_json jsonb not null,
  validated_plan_json jsonb not null,
  sizing_json jsonb not null,
  market_context_json jsonb,
  outcome text not null default 'PENDING' check (outcome in ('PENDING', 'WIN', 'LOSS', 'BREAKEVEN', 'SKIPPED')),
  actual_exit_price double precision,
  actual_r double precision,
  outcome_notes text not null default ''
);

create index if not exists idx_analyses_user_created
  on public.analyses (user_id, created_at desc);

create table if not exists public.analysis_images (
  id bigint generated always as identity primary key,
  analysis_id bigint not null references public.analyses (id) on delete cascade,
  user_id uuid not null references auth.users (id) on delete cascade,
  timeframe text not null,
  storage_path text not null,
  mime_type text not null,
  sort_order integer not null default 0
);

create index if not exists idx_analysis_images_analysis_order
  on public.analysis_images (analysis_id, sort_order);

create table if not exists public.user_settings (
  user_id uuid primary key references auth.users (id) on delete cascade,
  vision_provider text not null default 'gemini' check (vision_provider in ('gemini', 'mock')),
  gemini_model text not null default 'gemini-3.5-flash-lite',
  gemini_api_key text not null default '',
  default_risk_percent double precision not null default 1.0 check (default_risk_percent > 0 and default_risk_percent <= 25),
  default_min_rr double precision not null default 1.5 check (default_min_rr >= 0.5 and default_min_rr <= 10),
  default_timeframe text not null default '1H',
  default_account_size double precision not null default 10000 check (default_account_size > 0),
  updated_at timestamptz not null default now()
);

-- Enable Row-Level Security
alter table public.analyses enable row level security;
alter table public.analysis_images enable row level security;
alter table public.user_settings enable row level security;

-- Policies for public.analyses
drop policy if exists "analyses_select_own" on public.analyses;
create policy "analyses_select_own"
  on public.analyses for select
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "analyses_insert_own" on public.analyses;
create policy "analyses_insert_own"
  on public.analyses for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "analyses_update_own" on public.analyses;
create policy "analyses_update_own"
  on public.analyses for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "analyses_delete_own" on public.analyses;
create policy "analyses_delete_own"
  on public.analyses for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- Policies for public.analysis_images
drop policy if exists "analysis_images_select_own" on public.analysis_images;
create policy "analysis_images_select_own"
  on public.analysis_images for select
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "analysis_images_insert_own" on public.analysis_images;
create policy "analysis_images_insert_own"
  on public.analysis_images for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "analysis_images_delete_own" on public.analysis_images;
create policy "analysis_images_delete_own"
  on public.analysis_images for delete
  to authenticated
  using ((select auth.uid()) = user_id);

-- Policies for public.user_settings
drop policy if exists "user_settings_select_own" on public.user_settings;
create policy "user_settings_select_own"
  on public.user_settings for select
  to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "user_settings_insert_own" on public.user_settings;
create policy "user_settings_insert_own"
  on public.user_settings for insert
  to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "user_settings_update_own" on public.user_settings;
create policy "user_settings_update_own"
  on public.user_settings for update
  to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Private Storage bucket for chart screenshots
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'chart-uploads',
  'chart-uploads',
  false,
  10485760,
  array['image/png', 'image/jpeg', 'image/webp']
)
on conflict (id) do nothing;

drop policy if exists "chart_uploads_select_own" on storage.objects;
create policy "chart_uploads_select_own"
  on storage.objects for select
  to authenticated
  using (
    bucket_id = 'chart-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

drop policy if exists "chart_uploads_insert_own" on storage.objects;
create policy "chart_uploads_insert_own"
  on storage.objects for insert
  to authenticated
  with check (
    bucket_id = 'chart-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

drop policy if exists "chart_uploads_delete_own" on storage.objects;
create policy "chart_uploads_delete_own"
  on storage.objects for delete
  to authenticated
  using (
    bucket_id = 'chart-uploads'
    and (storage.foldername(name))[1] = (select auth.uid())::text
  );

-- Explicit table & sequence grants (RLS enforces auth.uid() = user_id)
grant usage on schema public to authenticated, service_role;
grant select, insert, update, delete on public.analyses, public.analysis_images, public.user_settings to authenticated, service_role;
grant usage, select on all sequences in schema public to authenticated, service_role;
