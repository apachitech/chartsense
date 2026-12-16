import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import {
  executeBrokerOrder,
  fetchBrokerQuote,
  fetchBrokerStatus,
} from "../api/client";

function fmt(val, digits = 4) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "—";
  const num = Number(val);
  if (Math.abs(num) >= 1000) return num.toLocaleString(undefined, { maximumFractionDigits: 2 });
  return num.toFixed(digits);
}

export default function OrderTicketModal({ analysis, onClose, onExecuted }) {
  const { plan, sizing } = analysis;
  const defaultVol =
    analysis.asset_type === "forex"
      ? sizing.forex_lots ?? sizing.position_size ?? 0.01
      : sizing.whole_units ?? sizing.position_size ?? 0.01;

  const [status, setStatus] = useState(null);
  const [quote, setQuote] = useState(null);
  const [loadingQuote, setLoadingQuote] = useState(true);
  const [orderType, setOrderType] = useState(
    plan.entry_type === "limit_retest" ? "limit" : "market"
  );
  const [volume, setVolume] = useState(String(defaultVol > 0 ? defaultVol : 0.01));
  const [entryPrice, setEntryPrice] = useState(String(plan.entry ?? ""));
  const [stopLoss, setStopLoss] = useState(String(plan.stop_loss ?? ""));
  const [takeProfit, setTakeProfit] = useState(
    String(plan.take_profit?.[0] ?? "")
  );
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState(null);
  const [idempotencyKey] = useState(
    () => `cs-${analysis.id}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
  );

  const loadBrokerInfo = async () => {
    setLoadingQuote(true);
    setError("");
    try {
      const st = await fetchBrokerStatus();
      setStatus(st);
      if (st.connected) {
        const q = await fetchBrokerQuote(analysis.symbol);
        setQuote(q);
        if (orderType === "market") {
          const livePx = plan.signal === "BUY" ? q.ask : q.bid;
          setEntryPrice(String(livePx));
        }
      }
    } catch (err) {
      setError(err.message || "Failed to load broker quote.");
    } finally {
      setLoadingQuote(false);
    }
  };

  useEffect(() => {
    loadBrokerInfo();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [analysis.id, analysis.symbol]);

  const liveExecPrice = quote
    ? plan.signal === "BUY"
      ? quote.ask
      : quote.bid
    : null;

  const driftPct =
    liveExecPrice && plan.entry
      ? ((Math.abs(liveExecPrice - plan.entry) / liveExecPrice) * 100).toFixed(3)
      : null;

  async function handleSubmit(e) {
    e.preventDefault();
    if (!confirmed) return;
    setSubmitting(true);
    setError("");
    try {
      const res = await executeBrokerOrder({
        analysis_id: analysis.id,
        symbol: analysis.symbol,
        asset_type: analysis.asset_type,
        side: plan.signal,
        order_type: orderType,
        volume: Number(volume),
        entry_price: Number(entryPrice),
        stop_loss: Number(stopLoss),
        take_profit: takeProfit ? Number(takeProfit) : null,
        risk_percent: analysis.risk_percent,
        confirmed_by_user: true,
        idempotency_key: idempotencyKey,
      });
      setReceipt(res);
      if (onExecuted) onExecuted(res);
    } catch (err) {
      setError(err.message || "Order rejected by safety guardrail.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-lg p-5 space-y-4 shadow-2xl max-h-[92vh] overflow-y-auto">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <div>
            <h3 className="text-base font-bold text-slate-100 flex items-center gap-2">
              MT5 Order Ticket · {analysis.symbol}
              <span
                className={`px-2 py-0.5 rounded text-[11px] font-mono ${
                  plan.signal === "BUY"
                    ? "bg-emerald-500/15 text-emerald-300"
                    : "bg-rose-500/15 text-rose-300"
                }`}
              >
                {plan.signal}
              </span>
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Human-in-the-loop confirmation with server-side safety guardrails
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Broker Mode & Live Quote */}
        <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">
              Broker Mode:{" "}
              <strong
                className={
                  status?.account_mode === "LIVE"
                    ? "text-rose-400"
                    : "text-cyan-300"
                }
              >
                {status?.account_mode || "Loading..."}
              </strong>
              {status?.server ? ` (${status.server})` : ""}
            </span>
            <button
              type="button"
              onClick={loadBrokerInfo}
              disabled={loadingQuote}
              className="text-cyan-400 hover:text-cyan-300 flex items-center gap-1"
            >
              <RefreshCw
                className={`w-3.5 h-3.5 ${loadingQuote ? "animate-spin" : ""}`}
              />
              Refresh Quote
            </button>
          </div>

          {quote && (
            <div className="grid grid-cols-3 gap-2 pt-1 font-mono">
              <div>
                <span className="text-slate-500 block">Bid</span>
                <span className="text-slate-200">{fmt(quote.bid, quote.digits)}</span>
              </div>
              <div>
                <span className="text-slate-500 block">Ask</span>
                <span className="text-slate-200">{fmt(quote.ask, quote.digits)}</span>
              </div>
              <div>
                <span className="text-slate-500 block">Drift vs Chart</span>
                <span
                  className={
                    Number(driftPct) > 0.5 ? "text-amber-300" : "text-emerald-300"
                  }
                >
                  {driftPct != null ? `${driftPct}%` : "—"}
                </span>
              </div>
            </div>
          )}
        </div>

        {status?.account_mode === "LIVE" && !status?.live_execution_enabled && (
          <div className="bg-rose-500/10 border border-rose-500/40 rounded-xl p-3 text-xs text-rose-200 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <span>
              <strong>LIVE Safety Lock Active:</strong> Connected MT5 account is
              LIVE and <code>MT5_ALLOW_LIVE=false</code>. Execution will be
              blocked unless you connect a Demo account.
            </span>
          </div>
        )}

        {receipt ? (
          <div className="bg-emerald-500/10 border border-emerald-500/40 rounded-xl p-4 space-y-2 text-xs text-emerald-200">
            <div className="font-bold text-sm text-emerald-300 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              Order Executed ({receipt.account_mode})
            </div>
            <div className="font-mono space-y-1">
              <div>Ticket: #{receipt.ticket}</div>
              <div>
                {receipt.side} {receipt.volume} {receipt.symbol} @{" "}
                {receipt.executed_price}
              </div>
              <div>
                SL: {receipt.stop_loss} · TP: {receipt.take_profit ?? "—"}
              </div>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="mt-2 w-full py-2 rounded-lg bg-emerald-500 text-slate-950 font-semibold"
            >
              Done
            </button>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-3">
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="text-slate-400 block mb-1">Order Type</label>
                <select
                  value={orderType}
                  onChange={(e) => {
                    const next = e.target.value;
                    setOrderType(next);
                    if (next === "market" && liveExecPrice) {
                      setEntryPrice(String(liveExecPrice));
                    } else if (next === "limit" && plan.entry) {
                      setEntryPrice(String(plan.entry));
                    }
                  }}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 font-mono text-slate-200"
                >
                  <option value="market">Market</option>
                  <option value="limit">Limit</option>
                </select>
              </div>
              <div>
                <label className="text-slate-400 block mb-1">
                  Volume ({sizing.unit_label})
                </label>
                <input
                  type="number"
                  step="any"
                  min="0.001"
                  required
                  value={volume}
                  onChange={(e) => setVolume(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 font-mono text-slate-200"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3 text-xs">
              <div>
                <label className="text-slate-400 block mb-1">Entry</label>
                <input
                  type="number"
                  step="any"
                  required
                  value={entryPrice}
                  onChange={(e) => setEntryPrice(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-2 font-mono text-cyan-300"
                />
              </div>
              <div>
                <label className="text-slate-400 block mb-1">Stop Loss *</label>
                <input
                  type="number"
                  step="any"
                  required
                  value={stopLoss}
                  onChange={(e) => setStopLoss(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-2 font-mono text-rose-400"
                />
              </div>
              <div>
                <label className="text-slate-400 block mb-1">Take Profit</label>
                <input
                  type="number"
                  step="any"
                  value={takeProfit}
                  onChange={(e) => setTakeProfit(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-800 rounded-lg px-2.5 py-2 font-mono text-emerald-400"
                />
              </div>
            </div>

            <div className="bg-slate-950 border border-slate-800 rounded-xl p-3 text-[11px] text-slate-400 flex items-start gap-2">
              <ShieldCheck className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
              <span>
                Guardrails checked server-side: mandatory SL side check, max
                risk cap, max open positions, daily loss circuit breaker, and
                slippage limit.
              </span>
            </div>

            <label className="flex items-start gap-2.5 text-xs text-slate-200 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={confirmed}
                onChange={(e) => setConfirmed(e.target.checked)}
                className="mt-0.5 accent-cyan-400"
              />
              <span>
                I have verified the live broker quote, attached Stop Loss, and
                position size, and confirm submitting this{" "}
                <strong>{status?.account_mode || "DEMO"}</strong> order.
              </span>
            </label>

            {error && (
              <div className="bg-rose-500/10 border border-rose-500/40 rounded-xl p-3 text-xs text-rose-200">
                {error}
              </div>
            )}

            <div className="flex gap-2.5 pt-1">
              <button
                type="button"
                onClick={onClose}
                className="flex-1 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!confirmed || submitting || !status?.connected}
                className="flex-1 py-2.5 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 disabled:text-slate-500 text-slate-950 text-xs font-bold transition"
              >
                {submitting ? "Submitting..." : "Confirm & Send Order"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
