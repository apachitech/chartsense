import React from "react";
import { ShieldAlert } from "lucide-react";

export default function DisclaimerBanner({ compact = false }) {
  return (
    <div
      className={`border border-amber-500/30 bg-amber-500/10 text-amber-200 rounded-xl flex items-start gap-3 ${
        compact ? "px-3.5 py-2.5 text-xs" : "px-4 py-3 text-xs sm:text-sm"
      }`}
    >
      <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
      <p className="leading-relaxed">
        <span className="font-semibold text-amber-300">
          Educational &amp; Demo-First Analysis:
        </span>{" "}
        ChartSense is not financial advice. Image-based analysis can misread
        prices or market context. MT5 order execution defaults to Demo /
        Simulated accounts with mandatory Stop Loss and manual confirmation —
        never risk capital you cannot afford to lose.
      </p>
    </div>
  );
}
