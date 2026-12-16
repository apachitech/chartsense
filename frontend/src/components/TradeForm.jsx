import React from "react";
import { Globe2, Play, RefreshCw, Sparkles } from "lucide-react";

const ASSET_TYPES = [
  { value: "forex", label: "Forex", presets: ["EURUSD", "GBPUSD", "USDJPY", "EURJPY"] },
  { value: "crypto", label: "Crypto", presets: ["BTCUSDT", "ETHUSDT", "SOLUSDT"] },
  { value: "stocks", label: "Stocks", presets: ["AAPL", "NVDA", "SPY", "TSLA"] },
  {
    value: "indices",
    label: "Indices / Deriv",
    presets: [
      "US100",
      "SPX500",
      "Volatility 75 Index",
      "Volatility 100 (1s) Index",
      "Boom 1000 Index",
      "Crash 1000 Index",
      "Step Index",
      "Jump 25 Index",
    ],
  },
  { value: "commodities", label: "Commodities", presets: ["XAUUSD", "XAGUSD", "USOIL"] },
];

const TIMEFRAMES = ["1M", "5M", "15M", "30M", "1H", "4H", "1D", "1W"];

export default function TradeForm({
  form,
  onChange,
  mode,
  slotsCount,
  loading,
  providerLabel,
  onSyncBrokerBalance,
  syncingBalance,
  onSubmit,
}) {
  const activeAsset =
    ASSET_TYPES.find((a) => a.value === form.assetType) || ASSET_TYPES[0];
  const riskUsd = ((Number(form.accountSize) || 0) * (Number(form.riskPercent) || 0)) / 100;

  return (
    <form
      onSubmit={onSubmit}
      className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-4"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold text-slate-100">
          Trade Context &amp; Risk Parameters
        </h2>
        <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-slate-950 border border-slate-800 text-slate-400">
          Provider: <span className="text-cyan-400">{providerLabel}</span>
        </span>
      </div>

      {/* Asset Type Pills */}
      <div>
        <label className="block text-xs font-medium text-slate-400 mb-2">
          Asset Type
        </label>
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {ASSET_TYPES.map((asset) => (
            <button
              key={asset.value}
              type="button"
              onClick={() =>
                onChange({
                  ...form,
                  assetType: asset.value,
                  symbol: asset.presets[0],
                })
              }
              className={`px-3 py-2 rounded-xl text-xs font-medium border transition ${
                form.assetType === asset.value
                  ? "bg-cyan-500/15 border-cyan-500/60 text-cyan-200"
                  : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200 hover:border-slate-700"
              }`}
            >
              {asset.label}
            </button>
          ))}
        </div>
      </div>

      {/* Symbol + Timeframe */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Symbol
          </label>
          <input
            type="text"
            required
            value={form.symbol}
            onChange={(e) =>
              onChange({ ...form, symbol: e.target.value })
            }
            placeholder="e.g. EURUSD, Volatility 75 Index, BTCUSDT"
            className="w-full bg-slate-950 border border-slate-800 focus:border-cyan-500 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100 focus:outline-none"
          />
          <div className="flex flex-wrap gap-1.5 mt-2">
            {activeAsset.presets.map((sym) => (
              <button
                key={sym}
                type="button"
                onClick={() => onChange({ ...form, symbol: sym })}
                className={`px-2 py-0.5 rounded text-[11px] font-mono border transition ${
                  form.symbol === sym
                    ? "bg-slate-800 border-cyan-500/50 text-cyan-300"
                    : "bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200"
                }`}
              >
                {sym}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            {mode === "mtf" ? "Primary Timeframe" : "Timeframe"}
          </label>
          <select
            value={form.timeframe}
            onChange={(e) => onChange({ ...form, timeframe: e.target.value })}
            disabled={mode === "mtf"}
            className="w-full bg-slate-950 border border-slate-800 focus:border-cyan-500 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100 focus:outline-none disabled:opacity-60"
          >
            {TIMEFRAMES.map((tf) => (
              <option key={tf} value={tf}>
                {tf}
              </option>
            ))}
          </select>
          <p className="text-[11px] text-slate-500 mt-1.5">
            {mode === "mtf"
              ? "Set each chart's timeframe in the preview cards above."
              : "Confirmed timeframe shown on the chart."}
          </p>
        </div>
      </div>

      {/* Account Size + Risk % */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label className="block text-xs font-medium text-slate-400">
              Account Size (USD)
            </label>
            {onSyncBrokerBalance && (
              <button
                type="button"
                onClick={onSyncBrokerBalance}
                disabled={syncingBalance}
                className="text-[11px] text-cyan-400 hover:text-cyan-300 flex items-center gap-1"
              >
                <RefreshCw
                  className={`w-3 h-3 ${syncingBalance ? "animate-spin" : ""}`}
                />
                Sync MT5 Balance
              </button>
            )}
          </div>
          <input
            type="number"
            min="10"
            step="any"
            required
            value={form.accountSize}
            onChange={(e) => onChange({ ...form, accountSize: e.target.value })}
            className="w-full bg-slate-950 border border-slate-800 focus:border-cyan-500 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100 focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-400 mb-1.5">
            Risk Per Trade (%)
          </label>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min="0.1"
              max="25"
              step="0.1"
              required
              value={form.riskPercent}
              onChange={(e) =>
                onChange({ ...form, riskPercent: e.target.value })
              }
              className="w-full bg-slate-950 border border-slate-800 focus:border-cyan-500 rounded-xl px-3.5 py-2.5 text-sm font-mono text-slate-100 focus:outline-none"
            />
            <span className="shrink-0 text-xs font-mono text-slate-400 bg-slate-950 border border-slate-800 rounded-xl px-3 py-2.5">
              ${riskUsd.toFixed(2)}
            </span>
          </div>
        </div>
      </div>

      <label className="flex items-center justify-between gap-3 bg-slate-950 border border-slate-800 rounded-xl px-3.5 py-2.5 cursor-pointer">
        <div className="flex items-center gap-2 text-xs text-slate-300">
          <Globe2 className="w-4 h-4 text-cyan-400 shrink-0" />
          <span>
            Live Market Context{" "}
            <span className="text-slate-500">
              (Live price check, real ATR(14), EMA(20), high-impact news)
            </span>
          </span>
        </div>
        <input
          type="checkbox"
          checked={Boolean(form.includeMarketContext)}
          onChange={(e) =>
            onChange({ ...form, includeMarketContext: e.target.checked })
          }
          className="accent-cyan-400 w-4 h-4"
        />
      </label>

      <button
        type="submit"
        disabled={loading || slotsCount === 0 || (mode === "mtf" && slotsCount < 2)}
        className="w-full py-3 px-4 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 disabled:text-slate-500 text-slate-950 font-semibold text-sm flex items-center justify-center gap-2 transition shadow-lg shadow-cyan-500/10"
      >
        {loading ? (
          <>
            <Sparkles className="w-4 h-4 animate-spin" />
            Analyzing chart &amp; validating guardrails...
          </>
        ) : (
          <>
            <Play className="w-4 h-4 fill-current" />
            {mode === "mtf" && slotsCount < 2
              ? "Add at least 2 charts for Multi-Timeframe Mode"
              : "Analyze Chart & Generate Trade Plan"}
          </>
        )}
      </button>
    </form>
  );
}
