import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Check, Trash2 } from "lucide-react";
import {
  deleteJournalEntry,
  fetchJournal,
  fetchJournalStats,
  updateJournalOutcome,
} from "../api/client";
import AnnotatedChart from "../components/AnnotatedChart";
import TradePlanCard from "../components/TradePlanCard";

const OUTCOMES = ["PENDING", "WIN", "LOSS", "BREAKEVEN", "SKIPPED"];

export default function JournalPage() {
  const [entries, setEntries] = useState([]);
  const [stats, setStats] = useState(null);
  const [selected, setSelected] = useState(null);
  const [filters, setFilters] = useState({ signal: "", outcome: "", search: "" });
  const [loading, setLoading] = useState(true);
  const [savingOutcome, setSavingOutcome] = useState(false);
  const [outcomeForm, setOutcomeForm] = useState({
    outcome: "PENDING",
    actual_exit_price: "",
    actual_r: "",
    outcome_notes: "",
  });

  const loadJournal = useCallback(async () => {
    setLoading(true);
    try {
      const [listData, statsData] = await Promise.all([
        fetchJournal(filters),
        fetchJournalStats(),
      ]);
      setEntries(listData);
      setStats(statsData);
      setSelected((prev) => {
        if (!listData.length) return null;
        if (prev) {
          const match = listData.find((e) => e.id === prev.id);
          if (match) return match;
        }
        return listData[0];
      });
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadJournal();
  }, [loadJournal]);

  useEffect(() => {
    if (selected) {
      setOutcomeForm({
        outcome: selected.outcome || "PENDING",
        actual_exit_price:
          selected.actual_exit_price != null
            ? String(selected.actual_exit_price)
            : "",
        actual_r: selected.actual_r != null ? String(selected.actual_r) : "",
        outcome_notes: selected.outcome_notes || "",
      });
    }
  }, [selected]);

  async function handleSaveOutcome(e) {
    e.preventDefault();
    if (!selected) return;
    setSavingOutcome(true);
    try {
      const updated = await updateJournalOutcome(selected.id, {
        outcome: outcomeForm.outcome,
        actual_exit_price: outcomeForm.actual_exit_price
          ? Number(outcomeForm.actual_exit_price)
          : null,
        actual_r: outcomeForm.actual_r ? Number(outcomeForm.actual_r) : null,
        outcome_notes: outcomeForm.outcome_notes,
      });
      setSelected(updated);
      await loadJournal();
    } finally {
      setSavingOutcome(false);
    }
  }

  async function handleDelete(id) {
    await deleteJournalEntry(id);
    if (selected?.id === id) setSelected(null);
    await loadJournal();
  }

  return (
    <div className="space-y-5">
      {/* Stats Row */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Saved Analyses</div>
            <div className="text-xl font-bold font-mono text-slate-100 mt-1">
              {stats.total_analyses}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Signals (B / S / W)</div>
            <div className="text-sm font-bold font-mono text-slate-200 mt-2">
              <span className="text-emerald-400">{stats.buy_count}</span> /{" "}
              <span className="text-rose-400">{stats.sell_count}</span> /{" "}
              <span className="text-amber-400">{stats.wait_count}</span>
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Logged Outcomes</div>
            <div className="text-xl font-bold font-mono text-slate-100 mt-1">
              {stats.logged_outcomes}
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Win Rate (W / L)</div>
            <div className="text-xl font-bold font-mono text-emerald-400 mt-1">
              {stats.win_rate != null ? `${stats.win_rate}%` : "—"}
              <span className="text-xs text-slate-500 ml-1.5">
                ({stats.wins}W/{stats.losses}L)
              </span>
            </div>
          </div>
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
            <div className="text-xs text-slate-400">Average Actual R</div>
            <div className="text-xl font-bold font-mono text-cyan-300 mt-1">
              {stats.avg_actual_r != null ? `${stats.avg_actual_r}R` : "—"}
            </div>
          </div>
        </div>
      )}

      {/* Filters */}
      <div className="bg-slate-900 border border-slate-800 rounded-2xl p-3.5 flex flex-wrap gap-3 items-center">
        <input
          type="text"
          placeholder="Search symbol..."
          value={filters.search}
          onChange={(e) => setFilters({ ...filters, search: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs font-mono text-slate-200 focus:outline-none focus:border-cyan-500"
        />
        <select
          value={filters.signal}
          onChange={(e) => setFilters({ ...filters, signal: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Signals</option>
          <option value="BUY">BUY</option>
          <option value="SELL">SELL</option>
          <option value="WAIT">WAIT</option>
        </select>
        <select
          value={filters.outcome}
          onChange={(e) => setFilters({ ...filters, outcome: e.target.value })}
          className="bg-slate-950 border border-slate-800 rounded-lg px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="">All Outcomes</option>
          {OUTCOMES.map((o) => (
            <option key={o} value={o}>
              {o}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">
          Loading trade journal...
        </div>
      ) : entries.length === 0 ? (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-10 text-center space-y-2">
          <BookOpen className="w-8 h-8 text-slate-600 mx-auto" />
          <div className="text-sm font-medium text-slate-300">
            No saved analyses yet
          </div>
          <p className="text-xs text-slate-500">
            Analyze a chart screenshot to automatically log it in your SQLite
            trade journal.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          {/* History List */}
          <div className="lg:col-span-4 space-y-2.5 max-h-[75vh] overflow-y-auto pr-1">
            {entries.map((item) => {
              const active = selected?.id === item.id;
              const badgeColor =
                item.plan.signal === "BUY"
                  ? "text-emerald-300 bg-emerald-500/15 border-emerald-500/30"
                  : item.plan.signal === "SELL"
                  ? "text-rose-300 bg-rose-500/15 border-rose-500/30"
                  : "text-amber-300 bg-amber-500/15 border-amber-500/30";
              return (
                <div
                  key={item.id}
                  onClick={() => setSelected(item)}
                  className={`p-3 rounded-xl border cursor-pointer transition flex gap-3 items-center ${
                    active
                      ? "bg-slate-800/80 border-cyan-500/60"
                      : "bg-slate-900 border-slate-800 hover:border-slate-700"
                  }`}
                >
                  {item.images?.[0] && (
                    <img
                      src={item.images[0].url}
                      alt={item.symbol}
                      className="w-16 h-12 rounded-lg object-cover bg-slate-950 border border-slate-800 shrink-0"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-sm text-slate-100 truncate">
                        {item.symbol}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded border text-[10px] font-bold ${badgeColor}`}
                      >
                        {item.plan.signal}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 flex items-center justify-between">
                      <span>
                        {item.timeframes.join("+")} · {item.outcome}
                      </span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          handleDelete(item.id);
                        }}
                        className="text-slate-500 hover:text-rose-400 p-1"
                        title="Delete entry"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Selected Entry Detail + Outcome Form */}
          {selected && (
            <div className="lg:col-span-8 space-y-4">
              <form
                onSubmit={handleSaveOutcome}
                className="bg-slate-900 border border-slate-800 rounded-2xl p-4 space-y-3"
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-100">
                    Log Paper-Trade Outcome (#{selected.id})
                  </h3>
                  <span className="text-xs text-slate-500">
                    {new Date(selected.created_at).toLocaleString()}
                  </span>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] text-slate-400 mb-1">
                      Outcome
                    </label>
                    <select
                      value={outcomeForm.outcome}
                      onChange={(e) =>
                        setOutcomeForm({
                          ...outcomeForm,
                          outcome: e.target.value,
                        })
                      }
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-slate-200"
                    >
                      {OUTCOMES.map((o) => (
                        <option key={o} value={o}>
                          {o}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-slate-400 mb-1">
                      Actual Exit Price (optional)
                    </label>
                    <input
                      type="number"
                      step="any"
                      value={outcomeForm.actual_exit_price}
                      onChange={(e) =>
                        setOutcomeForm({
                          ...outcomeForm,
                          actual_exit_price: e.target.value,
                        })
                      }
                      placeholder="Auto-calculates R"
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-slate-200"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] text-slate-400 mb-1">
                      Actual R Multiple (optional)
                    </label>
                    <input
                      type="number"
                      step="0.01"
                      value={outcomeForm.actual_r}
                      onChange={(e) =>
                        setOutcomeForm({
                          ...outcomeForm,
                          actual_r: e.target.value,
                        })
                      }
                      placeholder="e.g. 2.0 or -1.0"
                      className="w-full bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs font-mono text-slate-200"
                    />
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-3">
                  <input
                    type="text"
                    value={outcomeForm.outcome_notes}
                    onChange={(e) =>
                      setOutcomeForm({
                        ...outcomeForm,
                        outcome_notes: e.target.value,
                      })
                    }
                    placeholder="Notes (e.g., stopped out before news, hit TP1 cleanly)"
                    className="flex-1 bg-slate-950 border border-slate-800 rounded-lg px-3 py-2 text-xs text-slate-200"
                  />
                  <button
                    type="submit"
                    disabled={savingOutcome}
                    className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs flex items-center justify-center gap-1.5 shrink-0"
                  >
                    <Check className="w-3.5 h-3.5" />
                    {savingOutcome ? "Saving..." : "Save Outcome"}
                  </button>
                </div>
              </form>

              <AnnotatedChart images={selected.images} plan={selected.plan} />
              <TradePlanCard analysis={selected} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
