import React, { useState } from "react";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  Globe2,
  Send,
  ShieldCheck,
} from "lucide-react";
import OrderTicketModal from "./OrderTicketModal";

function fmtPrice(v) {
  if (v === null || v === undefined) return "—";
  const num = Number(v);
  if (Math.abs(num) < 10) return num.toFixed(4);
  if (Math.abs(num) < 1000) return num.toFixed(2);
  return num.toLocaleString(undefined, { maximumFractionDigits: 2 });
}

export default function TradePlanCard({ analysis }) {
  const [showJson, setShowJson] = useState(false);
  const [showOrderModal, setShowOrderModal] = useState(false);
  const { plan, sizing, market_context: mkt } = analysis;

  const signalStyles = {
    BUY: {
      badge: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
      banner: "bg-emerald-500/10 border-emerald-500/40 text-emerald-200",
      headline: "VERDICT: BUY — Long Setup",
      summary:
        plan.entry != null && plan.stop_loss != null
          ? `Entry ${fmtPrice(plan.entry)} · SL ${fmtPrice(plan.stop_loss)} · TP1 ${fmtPrice(plan.take_profit?.[0])}`
          : "Bullish setup confirmed",
      icon: ArrowUpRight,
    },
    SELL: {
      badge: "bg-rose-500/15 text-rose-300 border-rose-500/40",
      banner: "bg-rose-500/10 border-rose-500/40 text-rose-200",
      headline: "VERDICT: SELL — Short Setup",
      summary:
        plan.entry != null && plan.stop_loss != null
          ? `Entry ${fmtPrice(plan.entry)} · SL ${fmtPrice(plan.stop_loss)} · TP1 ${fmtPrice(plan.take_profit?.[0])}`
          : "Bearish setup confirmed",
      icon: ArrowDownRight,
    },
    WAIT: {
      badge: "bg-amber-500/15 text-amber-300 border-amber-500/40",
      banner: "bg-amber-500/10 border-amber-500/40 text-amber-200",
      headline: "VERDICT: WAIT — Stand Aside (No Trade)",
      summary:
        plan.warnings?.[0] ||
        "Setup does not meet criteria or risk/reward threshold.",
      icon: Clock,
    },
  };

  const style = signalStyles[plan.signal] || signalStyles.WAIT;
  const SignalIcon = style.icon;
  const indicatorEntries = Object.entries(plan.indicators_read || {});

  const strictOutputJson = {
    chart_readable: plan.chart_readable,
    signal: plan.signal,
    confidence: plan.confidence,
    trend: plan.trend,
    current_price: plan.current_price,
    entry: plan.entry,
    entry_type: plan.entry_type,
    stop_loss: plan.stop_loss,
    stop_method: plan.stop_method,
    take_profit: plan.take_profit,
    risk_reward: plan.risk_reward,
    pips: plan.pips,
    key_levels: plan.key_levels,
    patterns_detected: plan.patterns_detected,
    indicators_read: plan.indicators_read,
    reasoning: plan.reasoning,
    invalidation: plan.invalidation,
    warnings: plan.warnings,
  };

  return (
    <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-5">
      {/* Prominent BUY / SELL / WAIT Verdict Banner */}
      <div
        className={`rounded-xl border px-4 py-3.5 flex flex-wrap items-center justify-between gap-3 ${style.banner}`}
      >
        <div className="flex items-center gap-3">
          <span
            className={`inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl border text-base sm:text-lg font-extrabold tracking-wide ${style.badge}`}
          >
            <SignalIcon className="w-5 h-5" />
            {plan.signal}
          </span>
          <div>
            <div className="text-sm sm:text-base font-bold">{style.headline}</div>
            <div className="text-xs opacity-90 font-mono mt-0.5">
              {style.summary}
            </div>
          </div>
        </div>
        <div className="text-right font-mono">
          <div className="text-[11px] uppercase opacity-75">Confidence</div>
          <div className="text-lg font-bold">{plan.confidence}%</div>
        </div>
      </div>

      {/* Metadata Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-800">
        <div>
          <div className="text-base font-semibold text-slate-100 font-mono">
            {analysis.symbol}{" "}
            <span className="text-slate-400 text-xs uppercase">
              ({analysis.asset_type} · {analysis.timeframes.join(" + ")})
            </span>
          </div>
          <div className="text-xs text-slate-400 mt-0.5 flex flex-wrap items-center gap-2">
            <span>
              Trend:{" "}
              <strong className="text-slate-200 capitalize">{plan.trend}</strong>
            </span>
            {plan.current_price != null && (
              <>
                <span>•</span>
                <span>
                  Current:{" "}
                  <strong className="text-slate-200 font-mono">
                    {fmtPrice(plan.current_price)}
                  </strong>
                </span>
              </>
            )}
            <span>•</span>
            <span>
              Stop Method:{" "}
              <strong className="text-cyan-300">
                {plan.stop_method || "—"}
              </strong>
            </span>
          </div>
        </div>

        <div className="text-right flex items-center gap-3">
          {(plan.signal === "BUY" || plan.signal === "SELL") && (
            <button
              type="button"
              onClick={() => setShowOrderModal(true)}
              className="px-3.5 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs flex items-center gap-1.5 shadow transition"
            >
              <Send className="w-3.5 h-3.5" />
              Prepare MT5 Order...
            </button>
          )}
          <div>
            <div className="text-xs text-slate-400">Provider</div>
            <div className="text-xs font-mono text-slate-300">
              {analysis.provider_name}
            </div>
          </div>
        </div>
      </div>

      {/* Guardrail Alert if downgraded */}
      {plan.guardrail_triggered && (
        <div className="bg-amber-500/10 border border-amber-500/40 rounded-xl p-3.5 text-xs text-amber-200 flex items-start gap-2.5">
          <ShieldCheck className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-amber-300">
              Guardrail Downgrade Applied ({plan.original_signal} → {plan.signal})
            </div>
            <ul className="list-disc list-inside mt-1 space-y-0.5">
              {plan.validation_errors.map((err, i) => (
                <li key={i}>{err}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {/* Key Price Levels */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400 flex items-center justify-between gap-1">
            <span>Entry</span>
            {plan.entry_type && (
              <span className="px-1.5 py-0.5 rounded bg-cyan-500/15 text-cyan-300 text-[10px] font-mono lowercase">
                {plan.entry_type}
              </span>
            )}
          </div>
          <div className="text-base font-bold font-mono text-cyan-300 mt-1">
            {fmtPrice(plan.entry)}
          </div>
        </div>

        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Stop Loss
          </div>
          <div className="text-base font-bold font-mono text-rose-400 mt-1">
            {fmtPrice(plan.stop_loss)}
          </div>
          {plan.pips?.stop != null ? (
            <div className="text-[11px] font-mono text-slate-500 mt-0.5">
              {plan.pips.stop} pips
            </div>
          ) : sizing.stop_distance_pips != null ? (
            <div className="text-[11px] font-mono text-slate-500 mt-0.5">
              {sizing.stop_distance_pips} pips
            </div>
          ) : sizing.stop_distance_percent != null ? (
            <div className="text-[11px] font-mono text-slate-500 mt-0.5">
              {sizing.stop_distance_percent}%
            </div>
          ) : null}
        </div>

        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Take Profit
          </div>
          <div className="text-sm font-bold font-mono text-emerald-400 mt-1 space-y-0.5">
            {plan.take_profit.length > 0 ? (
              plan.take_profit.map((tp, i) => (
                <div key={i}>
                  TP{i + 1}: {fmtPrice(tp)}
                  {i === 0 && plan.pips?.tp1 != null ? (
                    <span className="text-[11px] text-slate-500 ml-1">
                      ({plan.pips.tp1}p)
                    </span>
                  ) : sizing.tp_distances_pips?.[i] != null ? (
                    <span className="text-[11px] text-slate-500 ml-1">
                      ({sizing.tp_distances_pips[i]}p)
                    </span>
                  ) : null}
                </div>
              ))
            ) : (
              <span>—</span>
            )}
          </div>
        </div>

        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3">
          <div className="text-[11px] uppercase tracking-wider text-slate-400">
            Risk : Reward
          </div>
          <div className="text-base font-bold font-mono text-slate-100 mt-1">
            {plan.risk_reward != null && plan.risk_reward > 0
              ? `1 : ${plan.risk_reward.toFixed(2)}`
              : "—"}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5">
            Min: 1:{analysis.min_rr}
          </div>
        </div>
      </div>

      {/* Asset-Aware Position Sizing */}
      <div className="bg-slate-950 border border-slate-800 rounded-xl p-3.5 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-200">
            Asset-Aware Position Sizing ({analysis.asset_type.toUpperCase()})
          </span>
          <span className="text-xs font-mono text-slate-400">
            Risk: ${sizing.risk_amount.toFixed(2)} ({sizing.risk_percent}% of $
            {sizing.account_size.toLocaleString()})
          </span>
        </div>

        {sizing.position_size != null ? (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1 text-xs">
            <div>
              <span className="text-slate-500 block">Recommended Size</span>
              <span className="font-mono font-semibold text-cyan-300 text-sm">
                {sizing.position_size} {sizing.unit_label}
              </span>
            </div>
            {sizing.whole_units != null && (
              <div>
                <span className="text-slate-500 block">
                  {analysis.asset_type === "forex" ? "Base Units" : "Whole Units"}
                </span>
                <span className="font-mono text-slate-200 text-sm">
                  {sizing.whole_units.toLocaleString()}
                </span>
              </div>
            )}
            {sizing.notional_value != null && (
              <div>
                <span className="text-slate-500 block">Notional Value</span>
                <span className="font-mono text-slate-200 text-sm">
                  ${sizing.notional_value.toLocaleString()}
                </span>
              </div>
            )}
            {sizing.pip_value_per_standard_lot != null && (
              <div>
                <span className="text-slate-500 block">Pip Value / Std Lot</span>
                <span className="font-mono text-slate-200 text-sm">
                  ${sizing.pip_value_per_standard_lot}
                </span>
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-slate-400">
            {sizing.notes?.[0] || "Position sizing unavailable for WAIT setup."}
          </p>
        )}

        {sizing.position_size != null && sizing.notes?.length > 0 && (
          <ul className="text-[11px] text-amber-300/90 list-disc list-inside pt-1">
            {sizing.notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        )}
      </div>

      {/* Live Market Context Strip */}
      {mkt && (
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3.5 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-semibold text-slate-200 flex items-center gap-1.5">
              <Globe2 className="w-3.5 h-3.5 text-cyan-400" />
              Live Market Context ({mkt.source})
            </span>
            {mkt.high_impact_imminent && (
              <span className="px-2 py-0.5 rounded bg-rose-500/15 border border-rose-500/40 text-[11px] font-semibold text-rose-300">
                High-Impact News &lt; 60m
              </span>
            )}
          </div>

          {mkt.live_price != null ? (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs font-mono">
              <div>
                <span className="text-slate-500 block font-sans">Live Price</span>
                <span className="text-slate-100 font-semibold">
                  {fmtPrice(mkt.live_price)}
                </span>
              </div>
              {mkt.atr_14 != null && (
                <div>
                  <span className="text-slate-500 block font-sans">Real ATR(14)</span>
                  <span className="text-slate-200">
                    {fmtPrice(mkt.atr_14)}
                    {mkt.volatility_pct != null ? ` (${mkt.volatility_pct}%)` : ""}
                  </span>
                </div>
              )}
              {mkt.ema_20 != null && (
                <div>
                  <span className="text-slate-500 block font-sans">Real EMA(20)</span>
                  <span className="text-slate-200">{fmtPrice(mkt.ema_20)}</span>
                </div>
              )}
              {mkt.spread_pips != null ? (
                <div>
                  <span className="text-slate-500 block font-sans">MT5 Spread</span>
                  <span className="text-slate-200">{mkt.spread_pips}</span>
                </div>
              ) : mkt.funding_rate != null ? (
                <div>
                  <span className="text-slate-500 block font-sans">Funding Rate</span>
                  <span className="text-slate-200">{mkt.funding_rate}%</span>
                </div>
              ) : null}
            </div>
          ) : (
            <p className="text-xs text-slate-500">
              {mkt.error || "Live quote unavailable."}
            </p>
          )}

          {mkt.upcoming_news?.length > 0 && (
            <div className="text-[11px] text-slate-400 pt-1">
              Next Event:{" "}
              <span className="text-slate-200">
                {mkt.upcoming_news[0].currency} {mkt.upcoming_news[0].title} (
                {mkt.upcoming_news[0].impact}) in{" "}
                {mkt.upcoming_news[0].minutes_until}m
              </span>
            </div>
          )}
        </div>
      )}

      {/* Reasoning & Invalidation */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3.5">
          <div className="text-xs font-semibold text-slate-300 mb-1.5">
            Reasoning
          </div>
          <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
            {plan.reasoning}
          </p>
        </div>
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3.5">
          <div className="text-xs font-semibold text-rose-300 mb-1.5">
            Invalidation Criteria
          </div>
          <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
            {plan.invalidation}
          </p>
        </div>
      </div>

      {/* Key Levels, Patterns, Visible Indicators */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 space-y-1.5">
          <div className="font-semibold text-slate-300">Key Levels</div>
          <div className="text-slate-400">
            Support:{" "}
            <span className="font-mono text-emerald-300">
              {plan.key_levels.support.length
                ? plan.key_levels.support.map(fmtPrice).join(", ")
                : "None"}
            </span>
          </div>
          <div className="text-slate-400">
            Resistance:{" "}
            <span className="font-mono text-rose-300">
              {plan.key_levels.resistance.length
                ? plan.key_levels.resistance.map(fmtPrice).join(", ")
                : "None"}
            </span>
          </div>
        </div>

        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 space-y-1.5">
          <div className="font-semibold text-slate-300">Patterns Detected</div>
          {plan.patterns_detected.length > 0 ? (
            <div className="flex flex-wrap gap-1.5">
              {plan.patterns_detected.map((p, i) => (
                <span
                  key={i}
                  className="px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-200"
                >
                  {p}
                </span>
              ))}
            </div>
          ) : (
            <span className="text-slate-500">None clearly visible</span>
          )}
        </div>

        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 space-y-1.5">
          <div className="font-semibold text-slate-300">
            Visible Indicators Only
          </div>
          {indicatorEntries.length > 0 ? (
            <div className="space-y-1">
              {indicatorEntries.map(([k, v]) => (
                <div key={k} className="flex justify-between gap-2">
                  <span className="text-slate-400">{k}</span>
                  <span className="font-mono text-slate-200 text-right">
                    {String(v)}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <span className="text-slate-500">No indicators visible on chart</span>
          )}
        </div>
      </div>

      {/* Warnings */}
      {plan.warnings.length > 0 && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3 text-xs text-amber-200 space-y-1">
          <div className="font-semibold text-amber-300 flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5" />
            Warnings
          </div>
          <ul className="list-disc list-inside space-y-0.5">
            {plan.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Collapsible Strict JSON */}
      <div>
        <button
          type="button"
          onClick={() => setShowJson((v) => !v)}
          className="text-xs text-slate-400 hover:text-slate-200 flex items-center gap-1.5"
        >
          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
          Strict Validated JSON
          {showJson ? (
            <ChevronUp className="w-3.5 h-3.5" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5" />
          )}
        </button>
        {showJson && (
          <pre className="mt-2 p-3 rounded-xl bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-300 overflow-x-auto">
            {JSON.stringify(strictOutputJson, null, 2)}
          </pre>
        )}
      </div>

      {showOrderModal && (
        <OrderTicketModal
          analysis={analysis}
          onClose={() => setShowOrderModal(false)}
        />
      )}
    </div>
  );
}
