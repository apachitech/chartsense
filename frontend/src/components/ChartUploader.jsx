import React, { useEffect, useRef } from "react";
import { ClipboardPaste, ImagePlus, Layers, Trash2, Upload } from "lucide-react";

const TIMEFRAME_OPTIONS = ["1M", "5M", "15M", "30M", "1H", "4H", "1D", "1W"];

export default function ChartUploader({
  mode,
  onModeChange,
  slots,
  onAddFiles,
  onRemoveSlot,
  onSlotTimeframeChange,
}) {
  const fileInputRef = useRef(null);

  useEffect(() => {
    function handlePaste(e) {
      const items = e.clipboardData?.items;
      if (!items) return;
      const pastedImages = [];
      for (const item of items) {
        if (item.type.startsWith("image/")) {
          const file = item.getAsFile();
          if (file) pastedImages.push(file);
        }
      }
      if (pastedImages.length > 0) {
        e.preventDefault();
        onAddFiles(pastedImages);
      }
    }
    window.addEventListener("paste", handlePaste);
    return () => window.removeEventListener("paste", handlePaste);
  }, [onAddFiles]);

  function handleDrop(e) {
    e.preventDefault();
    const files = Array.from(e.dataTransfer?.files || []).filter((f) =>
      f.type.startsWith("image/")
    );
    if (files.length > 0) {
      onAddFiles(files);
    }
  }

  function handleFileChange(e) {
    const files = Array.from(e.target.files || []);
    if (files.length > 0) {
      onAddFiles(files);
    }
    e.target.value = "";
  }

  const maxAllowed = mode === "mtf" ? 3 : 1;

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <ImagePlus className="w-4 h-4 text-cyan-400" />
            Chart Screenshot{mode === "mtf" ? "s" : ""}
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Upload, drag &amp; drop, or press{" "}
            <kbd className="px-1.5 py-0.5 bg-slate-800 border border-slate-700 rounded text-[11px] text-slate-300">
              Ctrl+V
            </kbd>{" "}
            to paste from clipboard
          </p>
        </div>

        <div className="inline-flex rounded-lg bg-slate-950 p-1 border border-slate-800">
          <button
            type="button"
            onClick={() => onModeChange("single")}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition ${
              mode === "single"
                ? "bg-slate-800 text-cyan-300 shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            Single Chart
          </button>
          <button
            type="button"
            onClick={() => onModeChange("mtf")}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition flex items-center gap-1.5 ${
              mode === "mtf"
                ? "bg-slate-800 text-cyan-300 shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            Multi-Timeframe (2–3)
          </button>
        </div>
      </div>

      {/* Drop Zone */}
      <div
        onDragOver={(e) => e.preventDefault()}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className="border-2 border-dashed border-slate-700 hover:border-cyan-500/60 bg-slate-950/60 rounded-xl p-5 text-center cursor-pointer transition group"
      >
        <input
          ref={fileInputRef}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          multiple={mode === "mtf"}
          onChange={handleFileChange}
          className="hidden"
        />
        <div className="flex flex-col items-center gap-2">
          <div className="w-10 h-10 rounded-full bg-slate-800/80 group-hover:bg-cyan-500/15 flex items-center justify-center text-cyan-400 transition">
            <Upload className="w-5 h-5" />
          </div>
          <div className="text-sm text-slate-200 font-medium">
            {slots.length === 0
              ? mode === "mtf"
                ? "Drop up to 3 chart screenshots (e.g., 4H + 1H + 15M)"
                : "Click or drop a trading chart screenshot (PNG, JPG, WEBP)"
              : slots.length < maxAllowed
              ? `Add another chart (${slots.length}/${maxAllowed} added)`
              : `Replace or manage uploaded chart${maxAllowed > 1 ? "s" : ""}`}
          </div>
          <div className="text-xs text-slate-500 flex items-center gap-1.5">
            <ClipboardPaste className="w-3.5 h-3.5" />
            Keep the right-hand price axis visible so ChartSense can verify exact prices
          </div>
        </div>
      </div>

      {/* Preview Slots */}
      {slots.length > 0 && (
        <div
          className={`grid gap-3 ${
            slots.length === 1
              ? "grid-cols-1"
              : slots.length === 2
              ? "grid-cols-1 sm:grid-cols-2"
              : "grid-cols-1 sm:grid-cols-3"
          }`}
        >
          {slots.map((slot, idx) => (
            <div
              key={slot.id}
              className="bg-slate-950 border border-slate-800 rounded-xl overflow-hidden flex flex-col"
            >
              <div className="relative aspect-video bg-slate-900">
                <img
                  src={slot.previewUrl}
                  alt={slot.file.name}
                  className="w-full h-full object-contain"
                />
                <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-slate-950/85 border border-slate-700 text-[11px] font-mono text-cyan-300">
                  #{idx + 1} {idx === 0 ? "(Primary)" : ""}
                </span>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onRemoveSlot(slot.id);
                  }}
                  title="Remove chart"
                  className="absolute top-2 right-2 p-1.5 rounded-lg bg-slate-950/85 hover:bg-rose-500/20 text-slate-300 hover:text-rose-400 border border-slate-700 transition"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
              <div className="p-2.5 flex items-center justify-between gap-2 border-t border-slate-800">
                <span className="text-xs text-slate-400 truncate">
                  {slot.file.name}
                </span>
                {mode === "mtf" && (
                  <select
                    value={slot.timeframe}
                    onChange={(e) =>
                      onSlotTimeframeChange(slot.id, e.target.value)
                    }
                    className="bg-slate-900 border border-slate-700 rounded-md px-2 py-1 text-xs font-mono text-slate-200 focus:outline-none focus:border-cyan-500"
                  >
                    {TIMEFRAME_OPTIONS.map((tf) => (
                      <option key={tf} value={tf}>
                        {tf}
                      </option>
                    ))}
                  </select>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
