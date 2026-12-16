import React, { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { analyzeCharts, fetchBrokerStatus } from "../api/client";
import AnnotatedChart from "../components/AnnotatedChart";
import ChartUploader from "../components/ChartUploader";
import TradeForm from "../components/TradeForm";
import TradePlanCard from "../components/TradePlanCard";

const DEFAULT_MTF_TIMEFRAMES = ["4H", "1H", "15M"];

export default function AnalyzePage({ settings, onSavedAnalysis }) {
  const [mode, setMode] = useState("single");
  const [slots, setSlots] = useState([]);
  const [form, setForm] = useState({
    assetType: "forex",
    symbol: "EURUSD",
    timeframe: settings?.default_timeframe || "1H",
    accountSize: String(settings?.default_account_size || 10000),
    riskPercent: String(settings?.default_risk_percent || 1.0),
    includeMarketContext: settings?.enable_market_context ?? true,
  });
  const [loading, setLoading] = useState(false);
  const [syncingBalance, setSyncingBalance] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const resultRef = useRef(null);

  useEffect(() => {
    if (result && resultRef.current) {
      resultRef.current.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [result]);

  useEffect(() => {
    if (settings) {
      setForm((prev) => ({
        ...prev,
        timeframe: settings.default_timeframe || prev.timeframe,
        accountSize: String(settings.default_account_size ?? prev.accountSize),
        riskPercent: String(settings.default_risk_percent ?? prev.riskPercent),
        includeMarketContext:
          settings.enable_market_context ?? prev.includeMarketContext,
      }));
    }
  }, [settings]);

  const handleModeChange = (nextMode) => {
    setMode(nextMode);
    if (nextMode === "single" && slots.length > 1) {
      const [first, ...rest] = slots;
      rest.forEach((s) => URL.revokeObjectURL(s.previewUrl));
      setSlots([first]);
    }
  };

  const handleAddFiles = useCallback(
    (incomingFiles) => {
      setError("");
      setSlots((prev) => {
        const limit = mode === "mtf" ? 3 : 1;
        if (mode === "single") {
          prev.forEach((s) => URL.revokeObjectURL(s.previewUrl));
          const file = incomingFiles[0];
          return [
            {
              id: `${Date.now()}-${Math.random()}`,
              file,
              previewUrl: URL.createObjectURL(file),
              timeframe: form.timeframe,
            },
          ];
        }
        const combined = [...prev];
        for (const file of incomingFiles) {
          if (combined.length >= limit) break;
          const idx = combined.length;
          combined.push({
            id: `${Date.now()}-${Math.random()}-${idx}`,
            file,
            previewUrl: URL.createObjectURL(file),
            timeframe: DEFAULT_MTF_TIMEFRAMES[idx] || form.timeframe,
          });
        }
        return combined;
      });
    },
    [mode, form.timeframe]
  );

  const handleRemoveSlot = (slotId) => {
    setSlots((prev) => {
      const target = prev.find((s) => s.id === slotId);
      if (target) URL.revokeObjectURL(target.previewUrl);
      return prev.filter((s) => s.id !== slotId);
    });
  };

  const handleSlotTimeframeChange = (slotId, timeframe) => {
    setSlots((prev) =>
      prev.map((s) => (s.id === slotId ? { ...s, timeframe } : s))
    );
  };

  const handleSyncBrokerBalance = async () => {
    setSyncingBalance(true);
    try {
      const status = await fetchBrokerStatus();
      if (status.connected && status.balance > 0) {
        setForm((prev) => ({ ...prev, accountSize: String(status.balance) }));
      } else if (status.error) {
        setError(status.error);
      }
    } catch (err) {
      setError(err.message || "Could not sync MT5 balance.");
    } finally {
      setSyncingBalance(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (slots.length === 0) return;
    setLoading(true);
    setError("");
    try {
      const timeframes =
        mode === "mtf"
          ? slots.map((s) => s.timeframe)
          : [form.timeframe];
      const data = await analyzeCharts({
        files: slots.map((s) => s.file),
        timeframes,
        assetType: form.assetType,
        symbol: form.symbol,
        accountSize: Number(form.accountSize),
        riskPercent: Number(form.riskPercent),
        includeMarketContext: form.includeMarketContext,
      });
      setResult(data);
      if (onSavedAnalysis) onSavedAnalysis();
    } catch (err) {
      setError(err.message || "Chart analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const providerLabel =
    settings?.vision_provider === "mock"
      ? "mock (offline)"
      : `${settings?.gemini_model || "gemini-3.5-flash-lite"}`;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-6 space-y-5">
          <ChartUploader
            mode={mode}
            onModeChange={handleModeChange}
            slots={slots}
            onAddFiles={handleAddFiles}
            onRemoveSlot={handleRemoveSlot}
            onSlotTimeframeChange={handleSlotTimeframeChange}
          />
        </div>
        <div className="lg:col-span-6">
          <TradeForm
            form={form}
            onChange={setForm}
            mode={mode}
            slotsCount={slots.length}
            loading={loading}
            providerLabel={providerLabel}
            onSyncBrokerBalance={handleSyncBrokerBalance}
            syncingBalance={syncingBalance}
            onSubmit={handleSubmit}
          />
        </div>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/40 text-rose-200 rounded-xl p-4 text-sm flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-rose-300">Analysis Error</div>
            <p className="text-xs sm:text-sm mt-0.5">{error}</p>
          </div>
        </div>
      )}

      {result && (
        <div ref={resultRef} className="space-y-5 scroll-mt-20">
          <TradePlanCard analysis={result} />
          <AnnotatedChart images={result.images} plan={result.plan} />
        </div>
      )}
    </div>
  );
}
