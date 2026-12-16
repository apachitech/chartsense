import { createClient } from "https://esm.sh/@supabase/supabase-js@2";
import { corsHeaders } from "../_shared/cors.ts";
import {
  fetchMarketContext,
  type MarketContextData,
} from "../_shared/market_context.ts";
import { buildAnalysisPrompt } from "../_shared/prompt.ts";
import { getVisionProvider, ProviderError } from "../_shared/providers.ts";
import { calculatePositionSizing } from "../_shared/sizing.ts";
import type { AssetType, ChartImageInput } from "../_shared/types.ts";
import { normalizeRawPlan, validateTradePlan } from "../_shared/validator.ts";

const DISCLAIMER_TEXT =
  "Educational paper-trading analysis only — NOT financial advice. " +
  "Image-based chart analysis can misread prices or market context. Never risk real capital blindly.";

const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
const ALLOWED_MIME: Record<string, string> = {
  "image/png": ".png",
  "image/jpeg": ".jpg",
  "image/jpg": ".jpg",
  "image/webp": ".webp",
};
const VALID_ASSETS = new Set<AssetType>([
  "forex",
  "crypto",
  "stocks",
  "indices",
  "commodities",
]);

function jsonResponse(body: unknown, status: number = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });
}

function parseTimeframes(raw: string, expectedCount: number): string[] {
  const cleaned = (raw || "").trim();
  if (!cleaned) return Array(expectedCount).fill("1H");
  if (cleaned.startsWith("[")) {
    try {
      const parsed = JSON.parse(cleaned);
      if (Array.isArray(parsed)) {
        return parsed.map((item) => String(item).trim() || "1H");
      }
    } catch {
      throw new Error("Invalid timeframes JSON.");
    }
  }
  const parts = cleaned
    .split(",")
    .map((p) => p.trim())
    .filter(Boolean);
  if (parts.length === 1 && expectedCount > 1) {
    return Array(expectedCount).fill(parts[0]);
  }
  return parts;
}

function resolveMimeType(file: File): string {
  const ct = (file.type || "").toLowerCase();
  if (ct in ALLOWED_MIME) return ct;
  const name = (file.name || "").toLowerCase();
  if (name.endsWith(".png")) return "image/png";
  if (name.endsWith(".jpg") || name.endsWith(".jpeg")) return "image/jpeg";
  if (name.endsWith(".webp")) return "image/webp";
  return ct || "application/octet-stream";
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders });
  }
  if (req.method !== "POST") {
    return jsonResponse({ detail: "Method not allowed" }, 405);
  }

  const supabaseUrl = Deno.env.get("SUPABASE_URL") ?? "";
  const supabaseAnonKey =
    Deno.env.get("SUPABASE_ANON_KEY") ??
    Deno.env.get("SUPABASE_PUBLISHABLE_KEY") ??
    req.headers.get("apikey") ??
    "";
  const authHeader = req.headers.get("Authorization") ?? "";
  const token = authHeader.replace(/^Bearer\s+/i, "").trim();

  if (!supabaseUrl || !supabaseAnonKey) {
    return jsonResponse({ detail: "Supabase environment not configured." }, 500);
  }
  if (!token) {
    return jsonResponse({ detail: "Authentication required." }, 401);
  }

  const supabase = createClient(supabaseUrl, supabaseAnonKey, {
    global: { headers: { Authorization: `Bearer ${token}` } },
  });

  const {
    data: { user },
    error: authError,
  } = await supabase.auth.getUser(token);
  if (authError || !user) {
    return jsonResponse({ detail: "Authentication required." }, 401);
  }

  let form: FormData;
  try {
    form = await req.formData();
  } catch {
    return jsonResponse({ detail: "Expected multipart/form-data payload." }, 400);
  }

  const files = form
    .getAll("files")
    .filter((item): item is File => item instanceof File);
  if (files.length === 0 || files.length > 3) {
    return jsonResponse(
      { detail: "Please upload between 1 and 3 chart screenshots." },
      400
    );
  }

  const rawAsset = String(form.get("asset_type") || "forex").toLowerCase() as AssetType;
  if (!VALID_ASSETS.has(rawAsset)) {
    return jsonResponse({ detail: `Invalid asset_type '${rawAsset}'.` }, 400);
  }

  const symbol = String(form.get("symbol") || "").trim().toUpperCase();
  if (!symbol) {
    return jsonResponse({ detail: "Symbol is required." }, 400);
  }

  const accountSize = Number(form.get("account_size"));
  const riskPercent = Number(form.get("risk_percent") || "1.0");
  if (!Number.isFinite(accountSize) || accountSize <= 0) {
    return jsonResponse({ detail: "account_size must be > 0." }, 400);
  }
  if (!Number.isFinite(riskPercent) || riskPercent <= 0 || riskPercent > 25) {
    return jsonResponse(
      { detail: "risk_percent must be between 0 and 25." },
      400
    );
  }

  let timeframes: string[];
  try {
    timeframes = parseTimeframes(
      String(form.get("timeframes") || "1H"),
      files.length
    );
  } catch (err) {
    return jsonResponse({ detail: String(err) }, 400);
  }
  if (timeframes.length !== files.length) {
    return jsonResponse(
      { detail: "Timeframes count must match uploaded image count." },
      400
    );
  }

  const { data: userSettings } = await supabase
    .from("user_settings")
    .select("*")
    .eq("user_id", user.id)
    .maybeSingle();

  const providerOverride = form.get("provider_override");
  const providerName = String(
    providerOverride ||
      userSettings?.vision_provider ||
      Deno.env.get("VISION_PROVIDER") ||
      "gemini"
  )
    .trim()
    .toLowerCase();

  const geminiModel = String(
    userSettings?.gemini_model ||
      Deno.env.get("GEMINI_MODEL") ||
      "gemini-3.5-flash-lite"
  ).trim();

  const geminiApiKey = String(
    (userSettings?.gemini_api_key && userSettings.gemini_api_key.trim()) ||
      Deno.env.get("GEMINI_API_KEY") ||
      ""
  ).trim();

  const minRr = Number(
    userSettings?.default_min_rr ?? Deno.env.get("DEFAULT_MIN_RR") ?? 1.5
  );

  const uploadedPaths: string[] = [];
  const imageInputs: ChartImageInput[] = [];
  const imageMeta: Array<{
    timeframe: string;
    storagePath: string;
    mimeType: string;
    sortOrder: number;
  }> = [];

  const cleanupStorage = async () => {
    if (uploadedPaths.length > 0) {
      await supabase.storage.from("chart-uploads").remove(uploadedPaths);
    }
  };

  try {
    for (let i = 0; i < files.length; i++) {
      const file = files[i];
      const mimeType = resolveMimeType(file);
      const ext = ALLOWED_MIME[mimeType];
      if (!ext) {
        await cleanupStorage();
        return jsonResponse(
          {
            detail: `Unsupported file type '${mimeType}'. Use PNG, JPEG, or WEBP.`,
          },
          400
        );
      }

      const bytes = new Uint8Array(await file.arrayBuffer());
      if (bytes.byteLength === 0) {
        await cleanupStorage();
        return jsonResponse({ detail: "Uploaded image file is empty." }, 400);
      }
      if (bytes.byteLength > MAX_UPLOAD_BYTES) {
        await cleanupStorage();
        return jsonResponse(
          { detail: "Uploaded image exceeds the 10 MB size limit." },
          400
        );
      }

      const storagePath = `${user.id}/${crypto.randomUUID()}${ext}`;
      const { error: uploadErr } = await supabase.storage
        .from("chart-uploads")
        .upload(storagePath, bytes, { contentType: mimeType, upsert: false });

      if (uploadErr) {
        await cleanupStorage();
        return jsonResponse(
          { detail: `Storage upload failed: ${uploadErr.message}` },
          500
        );
      }
      uploadedPaths.push(storagePath);

      const tf = timeframes[i] || "1H";
      imageInputs.push({
        data: bytes,
        mimeType,
        timeframe: tf,
        filename: file.name || storagePath,
      });
      imageMeta.push({
        timeframe: tf,
        storagePath,
        mimeType,
        sortOrder: i,
      });
    }

    const includeMarketCtx =
      String(form.get("include_market_context") ?? "true").toLowerCase() !==
      "false";
    let marketCtx: MarketContextData | null = null;
    if (includeMarketCtx) {
      marketCtx = await fetchMarketContext(
        rawAsset,
        symbol,
        timeframes[0] || "1H"
      );
    }

    const prompt = buildAnalysisPrompt({
      assetType: rawAsset,
      symbol,
      timeframes,
      accountSize,
      riskPercent,
      minRr,
      marketContext: marketCtx,
    });

    const provider = getVisionProvider(providerName, geminiApiKey, geminiModel);
    const rawDict = await provider.analyzeCharts(imageInputs, prompt, {
      assetType: rawAsset,
      symbol,
      timeframes,
      accountSize,
      riskPercent,
      minRr,
    });

    const rawPlan = normalizeRawPlan(rawDict);
    const checkLivePrice =
      marketCtx && provider.name !== "mock" ? marketCtx.live_price : null;
    const validatedPlan = validateTradePlan(
      rawPlan,
      minRr,
      rawAsset,
      symbol,
      checkLivePrice,
      3.0,
      Boolean(marketCtx?.high_impact_imminent)
    );
    const sizing = calculatePositionSizing({
      assetType: rawAsset,
      symbol,
      accountSize,
      riskPercent,
      entry: validatedPlan.entry,
      stopLoss: validatedPlan.stop_loss,
      takeProfit: validatedPlan.take_profit,
    });

    const { data: inserted, error: insertErr } = await supabase
      .from("analyses")
      .insert({
        user_id: user.id,
        asset_type: rawAsset,
        symbol,
        primary_timeframe: timeframes[0],
        timeframes,
        account_size: accountSize,
        risk_percent: riskPercent,
        min_rr: minRr,
        provider_name: provider.name,
        signal: validatedPlan.signal,
        confidence: validatedPlan.confidence,
        trend: validatedPlan.trend,
        raw_model_json: rawPlan,
        validated_plan_json: validatedPlan,
        sizing_json: sizing,
        market_context_json: marketCtx,
        outcome: "PENDING",
      })
      .select("*")
      .single();

    if (insertErr || !inserted) {
      await cleanupStorage();
      return jsonResponse(
        { detail: `Database insert failed: ${insertErr?.message}` },
        500
      );
    }

    const imageRowsPayload = imageMeta.map((m) => ({
      analysis_id: inserted.id,
      user_id: user.id,
      timeframe: m.timeframe,
      storage_path: m.storagePath,
      mime_type: m.mimeType,
      sort_order: m.sortOrder,
    }));

    const { data: insertedImages, error: imgInsertErr } = await supabase
      .from("analysis_images")
      .insert(imageRowsPayload)
      .select("*")
      .order("sort_order", { ascending: true });

    if (imgInsertErr) {
      await supabase.from("analyses").delete().eq("id", inserted.id);
      await cleanupStorage();
      return jsonResponse(
        { detail: `Image metadata insert failed: ${imgInsertErr.message}` },
        500
      );
    }

    const { data: signedList } = await supabase.storage
      .from("chart-uploads")
      .createSignedUrls(
        (insertedImages || []).map((img) => img.storage_path),
        3600
      );

    const imagesOut = (insertedImages || []).map((img, idx) => ({
      id: img.id,
      timeframe: img.timeframe,
      url: signedList?.[idx]?.signedUrl || "",
      mime_type: img.mime_type,
      sort_order: img.sort_order,
    }));

    return jsonResponse({
      id: inserted.id,
      created_at: inserted.created_at,
      asset_type: inserted.asset_type,
      symbol: inserted.symbol,
      primary_timeframe: inserted.primary_timeframe,
      timeframes: inserted.timeframes,
      account_size: inserted.account_size,
      risk_percent: inserted.risk_percent,
      min_rr: inserted.min_rr,
      provider_name: inserted.provider_name,
      plan: validatedPlan,
      sizing,
      market_context: marketCtx,
      images: imagesOut,
      outcome: inserted.outcome,
      actual_exit_price: inserted.actual_exit_price,
      actual_r: inserted.actual_r,
      outcome_notes: inserted.outcome_notes,
      disclaimer: DISCLAIMER_TEXT,
    });
  } catch (err) {
    await cleanupStorage();
    if (err instanceof ProviderError) {
      return jsonResponse({ detail: err.message }, 502);
    }
    return jsonResponse(
      { detail: `Failed to analyze chart: ${String(err)}` },
      500
    );
  }
});
