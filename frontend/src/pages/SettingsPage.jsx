import React, { useEffect, useState } from "react";
import { KeyRound, Save } from "lucide-react";
import { saveSettings } from "../api/client";

const TIMEFRAMES = ["1M", "5M", "15M", "30M", "1H", "4H", "1D", "1W"];

export default function SettingsPage({ settings, onUpdated }) {
  const [form, setForm] = useState({
    vision_provider: "gemini",
    gemini_model: "gemini-3.5-flash-lite",
    gemini_api_key: "",
    default_risk_percent: "1.0",
    default_min_rr: "1.5",
    default_timeframe: "1H",
    default_account_size: "10000",
    enable_market_context: true,
    broker_provider: "simulated",
  });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (settings) {
      setForm({
        vision_provider: settings.vision_provider || "gemini",
        gemini_model: settings.gemini_model || "gemini-3.5-flash-lite",
        gemini_api_key: "",
        default_risk_percent: String(settings.default_risk_percent ?? 1.0),
        default_min_rr: String(settings.default_min_rr ?? 1.5),
        default_timeframe: settings.default_timeframe || "1H",
        default_account_size: String(settings.default_account_size ?? 10000),
        enable_market_context: settings.enable_market_context ?? true,
        broker_provider: settings.broker_provider || "simulated",
      });
    }
  }, [settings]);

  async function handleSubmit(e) {
    e.preventDefault();
    setSaving(true);
    setMessage("");
    setError("");
    try {
      const updated = await saveSettings({
        vision_provider: form.vision_provider,
        gemini_model: form.gemini_model,
        gemini_api_key: form.gemini_api_key.trim() || null,
        default_risk_percent: Number(form.default_risk_percent),
        default_min_rr: Number(form.default_min_rr),
        default_timeframe: form.default_timeframe,
        default_account_size: Number(form.default_account_size),
        enable_market_context: form.enable_market_context,
        broker_provider: form.broker_provider,
      });
      setForm((prev) => ({ ...prev, gemini_api_key: "" }));
      setMessage("Settings saved successfully.");
      if (onUpdated) onUpdated(updated);
    } catch (err) {
      setError(err.message || "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  }

  async function handleClearKey() {
    setSaving(true);
    setMessage("");
    try {
      const updated = await saveSettings({ clear_api_key: true });
      setMessage("Stored API key override cleared (falling back to .env).");
      if (onUpdated) onUpdated(updated);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="max-w-2xl mx-auto bg-slate-900 border border-slate-800 rounded-2xl p-5 sm:p-6 space-y-5"
    >
      <div>
        <h2 className="text-base font-semibold text-slate-100">
          Analysis &amp; Guardrail Settings
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Preferences are saved to your active backend (Supabase or local SQLite
          override of <code>.env</code> defaults).
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Vision Provider
          </label>
          <select
            value={form.vision_provider}
            onChange={(e) =>
              setForm({ ...form, vision_provider: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-100"
          >
            <option value="gemini">Gemini Vision API (live)</option>
            <option value="mock">Mock Provider (offline demo)</option>
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Gemini Model
          </label>
          <input
            type="text"
            value={form.gemini_model}
            onChange={(e) => setForm({ ...form, gemini_model: e.target.value })}
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100"
          />
        </div>
      </div>

      {/* API Key */}
      <div className="bg-slate-950 border border-slate-800 rounded-xl p-4 space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <label className="text-xs font-medium text-slate-300 flex items-center gap-1.5">
            <KeyRound className="w-3.5 h-3.5 text-cyan-400" />
            Gemini API Key
          </label>
          <span className="text-[11px] font-mono text-slate-400">
            {settings?.has_api_key
              ? `Active: ${settings.api_key_masked}`
              : "Not configured"}
          </span>
        </div>
        <div className="flex gap-2">
          <input
            type="password"
            value={form.gemini_api_key}
            onChange={(e) =>
              setForm({ ...form, gemini_api_key: e.target.value })
            }
            placeholder="Paste new key to update (leave blank to keep current)"
            className="flex-1 bg-slate-900 border border-slate-700 rounded-xl px-3 py-2 text-xs font-mono text-slate-100"
          />
          {settings?.has_api_key && (
            <button
              type="button"
              onClick={handleClearKey}
              className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs text-slate-300"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Defaults */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Default Risk Per Trade (%)
          </label>
          <input
            type="number"
            min="0.1"
            max="25"
            step="0.1"
            value={form.default_risk_percent}
            onChange={(e) =>
              setForm({ ...form, default_risk_percent: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Minimum Risk : Reward (1 : X)
          </label>
          <input
            type="number"
            min="0.5"
            max="10"
            step="0.1"
            value={form.default_min_rr}
            onChange={(e) =>
              setForm({ ...form, default_min_rr: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Preferred Timeframe
          </label>
          <select
            value={form.default_timeframe}
            onChange={(e) =>
              setForm({ ...form, default_timeframe: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100"
          >
            {TIMEFRAMES.map((tf) => (
              <option key={tf} value={tf}>
                {tf}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Default Account Size (USD)
          </label>
          <input
            type="number"
            min="10"
            step="any"
            value={form.default_account_size}
            onChange={(e) =>
              setForm({ ...form, default_account_size: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            MT5 Broker Provider
          </label>
          <select
            value={form.broker_provider}
            onChange={(e) =>
              setForm({ ...form, broker_provider: e.target.value })
            }
            className="w-full bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 text-sm text-slate-100"
          >
            <option value="simulated">Simulated MT5 Demo (Built-in)</option>
            <option value="mt5">Windows MT5 Terminal (Demo/Live)</option>
          </select>
        </div>

        <div className="flex items-center">
          <label className="flex items-center gap-2.5 text-xs text-slate-300 cursor-pointer pt-4">
            <input
              type="checkbox"
              checked={Boolean(form.enable_market_context)}
              onChange={(e) =>
                setForm({ ...form, enable_market_context: e.target.checked })
              }
              className="accent-cyan-400 w-4 h-4"
            />
            <span>Enable Live Market Context by default</span>
          </label>
        </div>
      </div>

      {message && (
        <div className="text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 rounded-xl px-3.5 py-2.5">
          {message}
        </div>
      )}
      {error && (
        <div className="text-xs text-rose-300 bg-rose-500/10 border border-rose-500/30 rounded-xl px-3.5 py-2.5">
          {error}
        </div>
      )}

      <button
        type="submit"
        disabled={saving}
        className="w-full py-2.5 px-4 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-sm flex items-center justify-center gap-2 transition"
      >
        <Save className="w-4 h-4" />
        {saving ? "Saving..." : "Save Settings"}
      </button>
    </form>
  );
}
