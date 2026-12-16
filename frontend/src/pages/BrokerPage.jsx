import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  RefreshCw,
  ShieldAlert,
  Terminal,
  XCircle,
} from "lucide-react";
import {
  closeBrokerPosition,
  fetchBrokerOrders,
  fetchBrokerPositions,
  fetchBrokerStatus,
  saveSettings,
} from "../api/client";

export default function BrokerPage({ settings, onSettingsUpdated }) {
  const [status, setStatus] = useState(null);
  const [positions, setPositions] = useState([]);
  const [orders, setOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [switching, setSwitching] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const st = await fetchBrokerStatus();
      setStatus(st);
      const [pos, ord] = await Promise.all([
        st.connected ? fetchBrokerPositions().catch(() => []) : Promise.resolve([]),
        fetchBrokerOrders().catch(() => []),
      ]);
      setPositions(pos);
      setOrders(ord);
    } catch (err) {
      setError(err.message || "Unable to reach MT5 broker service.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  async function handleSwitchProvider(nextProvider) {
    setSwitching(true);
    try {
      const updated = await saveSettings({ broker_provider: nextProvider });
      if (onSettingsUpdated) onSettingsUpdated(updated);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setSwitching(false);
    }
  }

  async function handleClosePosition(ticket) {
    try {
      await closeBrokerPosition(ticket);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  const modeBadge =
    status?.account_mode === "LIVE"
      ? "bg-rose-500/15 text-rose-300 border-rose-500/40"
      : status?.account_mode === "DEMO"
      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/40"
      : status?.account_mode === "SIMULATED"
      ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/40"
      : "bg-slate-800 text-slate-400 border-slate-700";

  return (
    <div className="space-y-5">
      {/* Header & Provider Switch */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <Terminal className="w-5 h-5 text-cyan-400" />
            <h2 className="text-base font-semibold text-slate-100">
              MetaTrader 5 (MT5) Broker &amp; Execution
            </h2>
            {status && (
              <span
                className={`px-2.5 py-0.5 rounded-full border text-[11px] font-mono font-bold ${modeBadge}`}
              >
                {status.account_mode}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400">
            {status?.connected
              ? `Connected to ${status.server} (Login: ${status.login})`
              : status?.error || "Not connected"}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-slate-950 p-1 border border-slate-800">
            <button
              type="button"
              disabled={switching}
              onClick={() => handleSwitchProvider("simulated")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                (settings?.broker_provider || status?.broker_name) === "simulated"
                  ? "bg-slate-800 text-cyan-300"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Simulated MT5 Demo
            </button>
            <button
              type="button"
              disabled={switching}
              onClick={() => handleSwitchProvider("mt5")}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                (settings?.broker_provider || status?.broker_name) === "mt5"
                  ? "bg-slate-800 text-cyan-300"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Windows MT5 Terminal
            </button>
          </div>

          <button
            type="button"
            onClick={loadAll}
            disabled={loading}
            className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 hover:border-slate-700 text-xs text-slate-200 flex items-center gap-1.5"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`}
            />
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/40 rounded-xl p-3.5 text-xs text-rose-200 flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {status && !status.live_execution_enabled && (
        <div className="bg-amber-500/10 border border-amber-500/30 rounded-xl p-3.5 text-xs text-amber-200 flex items-start gap-2.5">
          <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
          <span>
            <strong>Demo-Only Safety Lock Active:</strong> Real-money{" "}
            <code>LIVE</code> MT5 accounts are blocked by default (
            <code>MT5_ALLOW_LIVE=false</code> in <code>.env</code>). Use a
            Demo account or Simulated MT5 Demo to test execution safely.
          </span>
        </div>
      )}

      {/* Account Summary */}
      {status?.connected && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Balance</div>
            <div className="text-lg font-bold font-mono text-slate-100 mt-1">
              ${status.balance.toLocaleString()}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Equity</div>
            <div className="text-lg font-bold font-mono text-cyan-300 mt-1">
              ${status.equity.toLocaleString()}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Free Margin</div>
            <div className="text-lg font-bold font-mono text-slate-200 mt-1">
              ${status.margin_free.toLocaleString()}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Daily PnL</div>
            <div
              className={`text-lg font-bold font-mono mt-1 ${
                status.daily_pnl >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {status.daily_pnl >= 0 ? "+" : ""}
              ${status.daily_pnl.toFixed(2)}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Open Positions</div>
            <div className="text-lg font-bold font-mono text-slate-100 mt-1">
              {status.open_positions_count}
            </div>
          </div>
        </div>
      )}

      {/* Open Positions */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
          <Activity className="w-4 h-4 text-cyan-400" />
          Open Positions ({positions.length})
        </h3>
        {positions.length === 0 ? (
          <p className="text-xs text-slate-500">No open positions.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left font-mono">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Ticket</th>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Side</th>
                  <th className="py-2 pr-3">Volume</th>
                  <th className="py-2 pr-3">Entry</th>
                  <th className="py-2 pr-3">SL</th>
                  <th className="py-2 pr-3">TP</th>
                  <th className="py-2 pr-3">PnL</th>
                  <th className="py-2 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {positions.map((pos) => (
                  <tr key={pos.ticket} className="text-slate-200">
                    <td className="py-2.5 pr-3">#{pos.ticket}</td>
                    <td className="py-2.5 pr-3 font-semibold">{pos.symbol}</td>
                    <td
                      className={`py-2.5 pr-3 font-bold ${
                        pos.side === "BUY" ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {pos.side}
                    </td>
                    <td className="py-2.5 pr-3">{pos.volume}</td>
                    <td className="py-2.5 pr-3">{pos.open_price}</td>
                    <td className="py-2.5 pr-3 text-rose-300">
                      {pos.stop_loss ?? "—"}
                    </td>
                    <td className="py-2.5 pr-3 text-emerald-300">
                      {pos.take_profit ?? "—"}
                    </td>
                    <td
                      className={`py-2.5 pr-3 ${
                        pos.profit >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      ${pos.profit.toFixed(2)}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => handleClosePosition(pos.ticket)}
                        className="px-2.5 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 inline-flex items-center gap-1"
                      >
                        <XCircle className="w-3 h-3" />
                        Close
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Execution Audit Log */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-4 sm:p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-100">
          Execution Audit Log ({orders.length})
        </h3>
        {orders.length === 0 ? (
          <p className="text-xs text-slate-500">
            No orders submitted yet. Analyze a chart and click &ldquo;Prepare MT5
            Order...&rdquo; on a BUY/SELL plan.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left font-mono">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 pr-3">Time</th>
                  <th className="py-2 pr-3">Mode</th>
                  <th className="py-2 pr-3">Symbol</th>
                  <th className="py-2 pr-3">Side</th>
                  <th className="py-2 pr-3">Vol</th>
                  <th className="py-2 pr-3">Exec Px</th>
                  <th className="py-2 pr-3">SL</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {orders.map((ord) => (
                  <tr key={ord.id} className="text-slate-200">
                    <td className="py-2 pr-3 text-slate-400">
                      {new Date(ord.created_at).toLocaleTimeString()}
                    </td>
                    <td className="py-2 pr-3">{ord.account_mode}</td>
                    <td className="py-2 pr-3 font-semibold">{ord.symbol}</td>
                    <td
                      className={`py-2 pr-3 ${
                        ord.side === "BUY" ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {ord.side}
                    </td>
                    <td className="py-2 pr-3">{ord.volume}</td>
                    <td className="py-2 pr-3">
                      {ord.executed_price ?? ord.requested_price}
                    </td>
                    <td className="py-2 pr-3 text-rose-300">{ord.stop_loss}</td>
                    <td className="py-2 pr-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          ord.status === "FILLED"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : ord.status === "CLOSED"
                            ? "bg-slate-800 text-slate-300"
                            : "bg-rose-500/15 text-rose-300"
                        }`}
                      >
                        {ord.status}
                      </span>
                    </td>
                    <td className="py-2 text-slate-400 font-sans max-w-xs truncate">
                      {ord.error_message ||
                        (ord.ticket ? `Ticket #${ord.ticket}` : "")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
