import {
  isSupabaseMode,
  SUPABASE_ANON_KEY,
  SUPABASE_URL,
  supabase,
} from "../lib/supabase";

const DISCLAIMER_TEXT =
  "Educational paper-trading analysis only — NOT financial advice. " +
  "Image-based chart analysis can misread prices or market context. Never risk real capital blindly.";

async function parseResponse(res) {
  const text = await res.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text };
    }
  }
  if (!res.ok) {
    const msg =
      (data && (data.detail || data.message)) ||
      `Request failed with status ${res.status}`;
    throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
  }
  return data;
}

function maskSecret(secret) {
  const cleaned = (secret || "").trim();
  if (!cleaned || cleaned === "your_gemini_api_key_here") return "";
  if (cleaned.length <= 8) return "*".repeat(cleaned.length);
  return `${cleaned.slice(0, 4)}...${cleaned.slice(-4)}`;
}

async function getSupabaseUserOrThrow() {
  const {
    data: { session },
    error,
  } = await supabase.auth.getSession();
  if (error || !session) {
    throw new Error("Please sign in first.");
  }
  return session;
}

async function signImagesMap(rows) {
  const paths = [];
  for (const row of rows) {
    for (const img of row.analysis_images || []) {
      if (img.storage_path) paths.push(img.storage_path);
    }
  }
  const urlByPath = new Map();
  if (paths.length > 0) {
    const { data: signed } = await supabase.storage
      .from("chart-uploads")
      .createSignedUrls(paths, 3600);
    if (signed) {
      signed.forEach((item, idx) => {
        if (item?.signedUrl) {
          urlByPath.set(paths[idx], item.signedUrl);
        }
      });
    }
  }
  return urlByPath;
}

function mapSupabaseAnalysisRow(row, urlByPath) {
  const sortedImages = [...(row.analysis_images || [])].sort(
    (a, b) => (a.sort_order ?? 0) - (b.sort_order ?? 0)
  );
  return {
    id: row.id,
    created_at: row.created_at,
    asset_type: row.asset_type,
    symbol: row.symbol,
    primary_timeframe: row.primary_timeframe,
    timeframes: row.timeframes || [],
    account_size: row.account_size,
    risk_percent: row.risk_percent,
    min_rr: row.min_rr,
    provider_name: row.provider_name,
    plan: row.validated_plan_json,
    sizing: row.sizing_json,
    market_context: row.market_context_json || null,
    images: sortedImages.map((img) => ({
      id: img.id,
      timeframe: img.timeframe,
      url: urlByPath.get(img.storage_path) || "",
      mime_type: img.mime_type,
      sort_order: img.sort_order,
    })),
    outcome: row.outcome,
    actual_exit_price: row.actual_exit_price,
    actual_r: row.actual_r,
    outcome_notes: row.outcome_notes || "",
    disclaimer: DISCLAIMER_TEXT,
  };
}

export async function analyzeCharts({
  files,
  timeframes,
  assetType,
  symbol,
  accountSize,
  riskPercent,
  providerOverride,
  includeMarketContext = true,
}) {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append("files", file);
  });
  formData.append("timeframes", JSON.stringify(timeframes));
  formData.append("asset_type", assetType);
  formData.append("symbol", symbol);
  formData.append("account_size", String(accountSize));
  formData.append("risk_percent", String(riskPercent));
  formData.append("include_market_context", includeMarketContext ? "true" : "false");
  if (providerOverride) {
    formData.append("provider_override", providerOverride);
  }

  if (isSupabaseMode) {
    const session = await getSupabaseUserOrThrow();
    const res = await fetch(`${SUPABASE_URL}/functions/v1/analyze`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${session.access_token}`,
        apikey: SUPABASE_ANON_KEY,
      },
      body: formData,
    });
    return parseResponse(res);
  }

  const res = await fetch("/api/analyze", {
    method: "POST",
    body: formData,
  });
  return parseResponse(res);
}

export async function fetchJournal(filters = {}) {
  if (isSupabaseMode) {
    await getSupabaseUserOrThrow();
    let query = supabase
      .from("analyses")
      .select("*, analysis_images(*)")
      .order("created_at", { ascending: false })
      .order("id", { ascending: false })
      .limit(100);

    if (filters.signal) query = query.eq("signal", filters.signal.toUpperCase());
    if (filters.assetType)
      query = query.eq("asset_type", filters.assetType.toLowerCase());
    if (filters.outcome)
      query = query.eq("outcome", filters.outcome.toUpperCase());
    if (filters.search)
      query = query.ilike("symbol", `%${filters.search.trim()}%`);

    const { data, error } = await query;
    if (error) throw new Error(error.message);
    const rows = data || [];
    const urlByPath = await signImagesMap(rows);
    return rows.map((r) => mapSupabaseAnalysisRow(r, urlByPath));
  }

  const params = new URLSearchParams();
  if (filters.signal) params.set("signal", filters.signal);
  if (filters.assetType) params.set("asset_type", filters.assetType);
  if (filters.outcome) params.set("outcome", filters.outcome);
  if (filters.search) params.set("search", filters.search);
  const qs = params.toString();
  const res = await fetch(`/api/journal${qs ? `?${qs}` : ""}`);
  return parseResponse(res);
}

export async function fetchJournalStats() {
  if (isSupabaseMode) {
    await getSupabaseUserOrThrow();
    const { data, error } = await supabase
      .from("analyses")
      .select("signal, outcome, actual_r");
    if (error) throw new Error(error.message);
    const rows = data || [];

    const total = rows.length;
    const buyCount = rows.filter((r) => r.signal === "BUY").length;
    const sellCount = rows.filter((r) => r.signal === "SELL").length;
    const waitCount = rows.filter((r) => r.signal === "WAIT").length;

    const wins = rows.filter((r) => r.outcome === "WIN").length;
    const losses = rows.filter((r) => r.outcome === "LOSS").length;
    const breakeven = rows.filter((r) => r.outcome === "BREAKEVEN").length;
    const skipped = rows.filter((r) => r.outcome === "SKIPPED").length;
    const logged = wins + losses + breakeven + skipped;

    const decided = wins + losses;
    const winRate =
      decided > 0 ? Math.round((wins / decided) * 1000) / 10 : null;

    const rValues = rows
      .map((r) => r.actual_r)
      .filter((v) => v !== null && v !== undefined && Number.isFinite(Number(v)))
      .map(Number);
    const avgActualR =
      rValues.length > 0
        ? Math.round(
            (rValues.reduce((acc, v) => acc + v, 0) / rValues.length) * 100
          ) / 100
        : null;

    return {
      total_analyses: total,
      buy_count: buyCount,
      sell_count: sellCount,
      wait_count: waitCount,
      logged_outcomes: logged,
      wins,
      losses,
      breakeven,
      skipped,
      win_rate: winRate,
      avg_actual_r: avgActualR,
    };
  }

  const res = await fetch("/api/journal/stats");
  return parseResponse(res);
}

export async function updateJournalOutcome(id, payload) {
  if (isSupabaseMode) {
    await getSupabaseUserOrThrow();
    const { data: existing, error: fetchErr } = await supabase
      .from("analyses")
      .select("validated_plan_json")
      .eq("id", id)
      .single();
    if (fetchErr) throw new Error(fetchErr.message);

    let actualR = payload.actual_r;
    if (
      (actualR === null || actualR === undefined) &&
      payload.actual_exit_price !== null &&
      payload.actual_exit_price !== undefined
    ) {
      const plan = existing?.validated_plan_json;
      if (
        plan &&
        plan.entry != null &&
        plan.stop_loss != null &&
        plan.entry !== plan.stop_loss &&
        (plan.signal === "BUY" || plan.signal === "SELL")
      ) {
        const risk = Math.abs(plan.entry - plan.stop_loss);
        actualR =
          plan.signal === "BUY"
            ? Math.round(((payload.actual_exit_price - plan.entry) / risk) * 100) /
              100
            : Math.round(((plan.entry - payload.actual_exit_price) / risk) * 100) /
              100;
      }
    }

    const { data: updated, error: updErr } = await supabase
      .from("analyses")
      .update({
        outcome: payload.outcome,
        actual_exit_price: payload.actual_exit_price,
        actual_r: actualR ?? null,
        outcome_notes: (payload.outcome_notes || "").trim(),
      })
      .eq("id", id)
      .select("*, analysis_images(*)")
      .single();

    if (updErr) throw new Error(updErr.message);
    const urlByPath = await signImagesMap([updated]);
    return mapSupabaseAnalysisRow(updated, urlByPath);
  }

  const res = await fetch(`/api/journal/${id}/outcome`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(res);
}

export async function deleteJournalEntry(id) {
  if (isSupabaseMode) {
    await getSupabaseUserOrThrow();
    const { data: imgs } = await supabase
      .from("analysis_images")
      .select("storage_path")
      .eq("analysis_id", id);

    const paths = (imgs || []).map((i) => i.storage_path).filter(Boolean);
    if (paths.length > 0) {
      await supabase.storage.from("chart-uploads").remove(paths);
    }

    const { error } = await supabase.from("analyses").delete().eq("id", id);
    if (error) throw new Error(error.message);
    return { deleted: true, id };
  }

  const res = await fetch(`/api/journal/${id}`, {
    method: "DELETE",
  });
  return parseResponse(res);
}

export async function fetchSettings() {
  if (isSupabaseMode) {
    const session = await getSupabaseUserOrThrow();
    const { data, error } = await supabase
      .from("user_settings")
      .select("*")
      .eq("user_id", session.user.id)
      .maybeSingle();
    if (error) throw new Error(error.message);

    const key = data?.gemini_api_key || "";
    return {
      vision_provider: data?.vision_provider || "gemini",
      gemini_model: data?.gemini_model || "gemini-3.5-flash-lite",
      has_api_key: Boolean(key),
      api_key_masked: maskSecret(key),
      default_risk_percent: Number(data?.default_risk_percent ?? 1.0),
      default_min_rr: Number(data?.default_min_rr ?? 1.5),
      default_timeframe: data?.default_timeframe || "1H",
      default_account_size: Number(data?.default_account_size ?? 10000),
    };
  }

  const res = await fetch("/api/settings");
  return parseResponse(res);
}

export async function saveSettings(payload) {
  if (isSupabaseMode) {
    const session = await getSupabaseUserOrThrow();
    const { data: existing } = await supabase
      .from("user_settings")
      .select("*")
      .eq("user_id", session.user.id)
      .maybeSingle();

    const nextRow = {
      user_id: session.user.id,
      vision_provider:
        payload.vision_provider ?? existing?.vision_provider ?? "gemini",
      gemini_model:
        (payload.gemini_model ?? existing?.gemini_model ?? "gemini-3.5-flash-lite").trim(),
      gemini_api_key: payload.clear_api_key
        ? ""
        : payload.gemini_api_key && payload.gemini_api_key.trim()
        ? payload.gemini_api_key.trim()
        : existing?.gemini_api_key || "",
      default_risk_percent:
        payload.default_risk_percent ?? existing?.default_risk_percent ?? 1.0,
      default_min_rr: payload.default_min_rr ?? existing?.default_min_rr ?? 1.5,
      default_timeframe:
        (payload.default_timeframe ?? existing?.default_timeframe ?? "1H").trim(),
      default_account_size:
        payload.default_account_size ?? existing?.default_account_size ?? 10000,
      updated_at: new Date().toISOString(),
    };

    const { data: saved, error } = await supabase
      .from("user_settings")
      .upsert(nextRow, { onConflict: "user_id" })
      .select("*")
      .single();
    if (error) throw new Error(error.message);

    const key = saved.gemini_api_key || "";
    return {
      vision_provider: saved.vision_provider,
      gemini_model: saved.gemini_model,
      has_api_key: Boolean(key),
      api_key_masked: maskSecret(key),
      default_risk_percent: Number(saved.default_risk_percent),
      default_min_rr: Number(saved.default_min_rr),
      default_timeframe: saved.default_timeframe,
      default_account_size: Number(saved.default_account_size),
    };
  }

    const res = await fetch("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(res);
}

const MT5_BRIDGE_BASE = (import.meta.env.VITE_MT5_BRIDGE_URL || "").trim().replace(/\/+$/, "");

function brokerUrl(path) {
  if (!isSupabaseMode) return path;
  if (MT5_BRIDGE_BASE) return `${MT5_BRIDGE_BASE}${path}`;
  throw new Error(
    "MT5 broker & execution endpoints require the local Windows FastAPI backend (or VITE_MT5_BRIDGE_URL)."
  );
}

export async function fetchMarketContext(assetType, symbol, timeframe = "1H") {
  const path = `/api/market-context/${encodeURIComponent(assetType)}/${encodeURIComponent(
    symbol
  )}?timeframe=${encodeURIComponent(timeframe)}`;
  const res = await fetch(brokerUrl(path));
  return parseResponse(res);
}

export async function fetchBrokerStatus() {
  const res = await fetch(brokerUrl("/api/broker/status"));
  return parseResponse(res);
}

export async function fetchBrokerQuote(symbol) {
  const res = await fetch(
    brokerUrl(`/api/broker/quote/${encodeURIComponent(symbol)}`)
  );
  return parseResponse(res);
}

export async function fetchBrokerPositions() {
  const res = await fetch(brokerUrl("/api/broker/positions"));
  return parseResponse(res);
}

export async function fetchBrokerOrders() {
  const res = await fetch(brokerUrl("/api/broker/orders"));
  return parseResponse(res);
}

export async function executeBrokerOrder(payload) {
  const res = await fetch(brokerUrl("/api/broker/execute"), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseResponse(res);
}

export async function closeBrokerPosition(ticket) {
  const res = await fetch(brokerUrl(`/api/broker/positions/${ticket}/close`), {
    method: "POST",
  });
  return parseResponse(res);
}
