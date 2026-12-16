import React, { useEffect, useState } from "react";
import {
  BookOpen,
  CandlestickChart,
  LogOut,
  Settings,
  Sparkles,
  Terminal,
} from "lucide-react";
import { fetchSettings } from "./api/client";
import AuthGate from "./components/AuthGate";
import DisclaimerBanner from "./components/DisclaimerBanner";
import { isSupabaseMode, supabase } from "./lib/supabase";
import AnalyzePage from "./pages/AnalyzePage";
import BrokerPage from "./pages/BrokerPage";
import JournalPage from "./pages/JournalPage";
import SettingsPage from "./pages/SettingsPage";

const TABS = [
  { id: "analyze", label: "Analyze", icon: Sparkles },
  { id: "broker", label: "Broker / MT5", icon: Terminal },
  { id: "journal", label: "Trade Journal", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

const DEFAULT_SETTINGS = {
  vision_provider: "gemini",
  gemini_model: "gemini-3.5-flash-lite",
  has_api_key: false,
  api_key_masked: "",
  default_risk_percent: 1.0,
  default_min_rr: 1.5,
  default_timeframe: "1H",
  default_account_size: 10000,
};

export default function App() {
  const [activeTab, setActiveTab] = useState("analyze");
  const [settings, setSettings] = useState(null);
  const [journalRefreshKey, setJournalRefreshKey] = useState(0);
  const [session, setSession] = useState(null);
  const [authReady, setAuthReady] = useState(!isSupabaseMode);

  useEffect(() => {
    if (!isSupabaseMode || !supabase) return;

    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session ?? null);
      setAuthReady(true);
    });

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession ?? null);
      setAuthReady(true);
    });

    return () => subscription.unsubscribe();
  }, []);

  useEffect(() => {
    if (isSupabaseMode && !session) return;
    fetchSettings()
      .then(setSettings)
      .catch(() => setSettings(DEFAULT_SETTINGS));
  }, [session]);

  if (!authReady) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-400 flex items-center justify-center text-sm">
        Loading ChartSense...
      </div>
    );
  }

  if (isSupabaseMode && !session) {
    return <AuthGate />;
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
              <CandlestickChart className="w-5 h-5" />
            </div>
            <div>
              <span className="font-bold text-base tracking-tight text-slate-100">
                ChartSense
              </span>
              <span className="hidden sm:inline-block ml-2 text-[11px] px-2 py-0.5 rounded-full bg-slate-900 border border-slate-800 text-slate-400">
                Paper-Trading Only
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <nav className="flex items-center gap-1 bg-slate-900 border border-slate-800 rounded-xl p-1">
              {TABS.map((tab) => {
                const Icon = tab.icon;
                const active = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setActiveTab(tab.id)}
                    className={`px-3 py-1.5 rounded-lg text-xs sm:text-sm font-medium flex items-center gap-1.5 transition ${
                      active
                        ? "bg-slate-800 text-cyan-300 shadow"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    <span className="hidden xs:inline sm:inline">
                      {tab.label}
                    </span>
                  </button>
                );
              })}
            </nav>

            {isSupabaseMode && session?.user && (
              <button
                type="button"
                onClick={() => supabase.auth.signOut()}
                title={`Sign out (${session.user.email})`}
                className="px-2.5 py-2 rounded-xl bg-slate-900 border border-slate-800 hover:border-slate-700 text-xs text-slate-400 hover:text-rose-300 flex items-center gap-1.5 transition"
              >
                <LogOut className="w-3.5 h-3.5" />
                <span className="hidden md:inline">Sign Out</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-5 space-y-5">
        <DisclaimerBanner compact />

        {activeTab === "analyze" && (
          <AnalyzePage
            settings={settings}
            onSavedAnalysis={() => setJournalRefreshKey((k) => k + 1)}
          />
        )}
        {activeTab === "broker" && (
          <BrokerPage settings={settings} onSettingsUpdated={setSettings} />
        )}
        {activeTab === "journal" && <JournalPage key={journalRefreshKey} />}
        {activeTab === "settings" && (
          <SettingsPage settings={settings} onUpdated={setSettings} />
        )}
      </main>
    </div>
  );
}
