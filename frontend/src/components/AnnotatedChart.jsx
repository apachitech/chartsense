import React, { useEffect, useMemo, useState } from "react";
import { Eye, EyeOff, SlidersHorizontal } from "lucide-react";

function formatPrice(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "-";
  const num = Number(val);
  if (Math.abs(num) < 10) return num.toFixed(4);
  if (Math.abs(num) < 1000) return num.toFixed(2);
  return num.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export default function AnnotatedChart({ images, plan }) {
  const [activeIdx, setActiveIdx] = useState(0);
  const [showOverlay, setShowOverlay] = useState(true);
  const [showSR, setShowSR] = useState(true);
  const [showCalibrate, setShowCalibrate] = useState(false);

  const initialBounds = useMemo(() => {
    const candidates = [
      plan?.current_price,
      plan?.entry,
      plan?.stop_loss,
      ...(plan?.take_profit || []),
      ...(plan?.key_levels?.support || []),
      ...(plan?.key_levels?.resistance || []),
    ].filter((v) => typeof v === "number" && Number.isFinite(v));
    if (candidates.length >= 2) {
      const lo = Math.min(...candidates);
      const hi = Math.max(...candidates);
      const pad = Math.max((hi - lo) * 0.18, hi * 0.002);
      return { min: lo - pad, max: hi + pad };
    }
    return null;
  }, [plan]);

  const [bounds, setBounds] = useState(initialBounds);
  const [topPadPct, setTopPadPct] = useState(7);
  const [bottomPadPct, setBottomPadPct] = useState(8);

  useEffect(() => {
    setBounds(initialBounds);
    setActiveIdx(0);
  }, [initialBounds, images]);

  const currentImage = images?.[activeIdx] || images?.[0];
  if (!currentImage) return null;

  const canRenderLines =
    showOverlay &&
    activeIdx === 0 &&
    bounds &&
    bounds.max > bounds.min &&
    plan?.chart_readable !== false;

  function priceToTopPct(price) {
    if (!bounds || bounds.max <= bounds.min) return null;
    const ratio = (bounds.max - price) / (bounds.max - bounds.min);
    const usable = 100 - topPadPct - bottomPadPct;
    const pct = topPadPct + ratio * usable;
    return Math.max(2, Math.min(98, pct));
  }

  const lines = [];
  if (canRenderLines) {
    if (typeof plan.current_price === "number") {
      lines.push({
        label: `CURRENT ${formatPrice(plan.current_price)}`,
        price: plan.current_price,
        color: "#f59e0b",
        dashed: true,
      });
    }
    if (typeof plan.entry === "number") {
      lines.push({
        label: `ENTRY ${formatPrice(plan.entry)}`,
        price: plan.entry,
        color: "#22d3ee",
        dashed: false,
      });
    }
    if (typeof plan.stop_loss === "number") {
      lines.push({
        label: `SL ${formatPrice(plan.stop_loss)}`,
        price: plan.stop_loss,
        color: "#f43f5e",
        dashed: false,
      });
    }
    (plan.take_profit || []).forEach((tp, idx) => {
      lines.push({
        label: `TP${idx + 1} ${formatPrice(tp)}`,
        price: tp,
        color: "#10b981",
        dashed: false,
      });
    });
    if (showSR) {
      (plan.key_levels?.support || []).forEach((s) => {
        lines.push({
          label: `SUP ${formatPrice(s)}`,
          price: s,
          color: "#34d399",
          dashed: true,
        });
      });
      (plan.key_levels?.resistance || []).forEach((r) => {
        lines.push({
          label: `RES ${formatPrice(r)}`,
          price: r,
          color: "#fb7185",
          dashed: true,
        });
      });
    }
  }

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h3 className="text-sm font-semibold text-slate-100">
            Annotated Chart Overlay
          </h3>
          <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-400">
            Approximate overlay
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {images.length > 1 && (
            <div className="inline-flex rounded-lg bg-slate-950 p-0.5 border border-slate-800">
              {images.map((img, i) => (
                <button
                  key={img.id || i}
                  type="button"
                  onClick={() => setActiveIdx(i)}
                  className={`px-2.5 py-1 rounded-md text-xs font-mono transition ${
                    activeIdx === i
                      ? "bg-slate-800 text-cyan-300"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {img.timeframe}
                </button>
              ))}
            </div>
          )}

          <button
            type="button"
            onClick={() => setShowSR((v) => !v)}
            className={`px-2.5 py-1 rounded-lg text-xs border transition ${
              showSR
                ? "bg-slate-800 border-slate-700 text-slate-200"
                : "bg-slate-950 border-slate-800 text-slate-500"
            }`}
          >
            S/R
          </button>

          <button
            type="button"
            onClick={() => setShowOverlay((v) => !v)}
            className="px-2.5 py-1 rounded-lg text-xs bg-slate-950 border border-slate-800 text-slate-300 hover:border-slate-700 flex items-center gap-1.5"
          >
            {showOverlay ? (
              <>
                <Eye className="w-3.5 h-3.5 text-cyan-400" /> Lines On
              </>
            ) : (
              <>
                <EyeOff className="w-3.5 h-3.5 text-slate-500" /> Lines Off
              </>
            )}
          </button>

          {bounds && (
            <button
              type="button"
              onClick={() => setShowCalibrate((v) => !v)}
              className="px-2.5 py-1 rounded-lg text-xs bg-slate-950 border border-slate-800 text-slate-300 hover:border-slate-700 flex items-center gap-1.5"
            >
              <SlidersHorizontal className="w-3.5 h-3.5 text-cyan-400" />
              Align
            </button>
          )}
        </div>
      </div>

      {/* Image + SVG Overlay */}
      <div className="relative rounded-xl overflow-hidden bg-slate-950 border border-slate-800">
        <img
          src={currentImage.url}
          alt={`Chart ${currentImage.timeframe}`}
          className="w-full h-auto block select-none"
        />

        {canRenderLines && (
          <svg
            viewBox="0 0 1000 600"
            preserveAspectRatio="none"
            className="absolute inset-0 w-full h-full pointer-events-none"
          >
            {lines.map((line, i) => {
              const pct = priceToTopPct(line.price);
              if (pct === null) return null;
              const y = (pct / 100) * 600;
              return (
                <g key={`${line.label}-${i}`}>
                  <line
                    x1="10"
                    x2="990"
                    y1={y}
                    y2={y}
                    stroke={line.color}
                    strokeWidth={line.dashed ? "1.6" : "2.2"}
                    strokeDasharray={line.dashed ? "7 5" : undefined}
                    strokeOpacity={line.dashed ? "0.7" : "0.95"}
                  />
                  <rect
                    x="14"
                    y={Math.max(4, y - 18)}
                    width={Math.max(92, line.label.length * 7.4 + 14)}
                    height="17"
                    rx="4"
                    fill="#020617"
                    fillOpacity="0.88"
                    stroke={line.color}
                    strokeWidth="1"
                  />
                  <text
                    x="21"
                    y={Math.max(16, y - 6)}
                    fill={line.color}
                    fontSize="11"
                    fontFamily="monospace"
                    fontWeight="bold"
                  >
                    {line.label}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>

      {activeIdx > 0 && (
        <p className="text-xs text-slate-400">
          Price-level overlay is mapped to Chart #1 ({images[0]?.timeframe}).
          Switch back to {images[0]?.timeframe} to inspect Entry/SL/TP lines.
        </p>
      )}

      {showCalibrate && bounds && (
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <label className="space-y-1">
            <span className="text-slate-400 block">Axis Max Price</span>
            <input
              type="number"
              step="any"
              value={bounds.max}
              onChange={(e) =>
                setBounds({ ...bounds, max: Number(e.target.value) })
              }
              className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-slate-200"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400 block">Axis Min Price</span>
            <input
              type="number"
              step="any"
              value={bounds.min}
              onChange={(e) =>
                setBounds({ ...bounds, min: Number(e.target.value) })
              }
              className="w-full bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-slate-200"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400 block">
              Top Margin ({topPadPct}%)
            </span>
            <input
              type="range"
              min="0"
              max="25"
              value={topPadPct}
              onChange={(e) => setTopPadPct(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </label>
          <label className="space-y-1">
            <span className="text-slate-400 block">
              Bottom Margin ({bottomPadPct}%)
            </span>
            <input
              type="range"
              min="0"
              max="35"
              value={bottomPadPct}
              onChange={(e) => setBottomPadPct(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </label>
        </div>
      )}
    </div>
  );
}
