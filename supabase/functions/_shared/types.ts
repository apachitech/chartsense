export type AssetType =
  | "forex"
  | "crypto"
  | "stocks"
  | "indices"
  | "commodities";

export type SignalType = "BUY" | "SELL" | "WAIT";
export type TrendType = "uptrend" | "downtrend" | "range";
export type EntryType = "market" | "limit_retest" | "breakout";
export type StopMethodType = "structure" | "atr" | "both";
export type OutcomeType =
  | "PENDING"
  | "WIN"
  | "LOSS"
  | "BREAKEVEN"
  | "SKIPPED";

export interface KeyLevels {
  support: number[];
  resistance: number[];
}

export interface PipsInfo {
  stop: number;
  tp1: number;
}

export interface RawTradePlan {
  chart_readable: boolean;
  signal: SignalType;
  confidence: number;
  trend: TrendType;
  current_price: number | null;
  entry: number | null;
  entry_type: EntryType | null;
  stop_loss: number | null;
  stop_method: StopMethodType | null;
  take_profit: number[];
  risk_reward: number | null;
  pips: PipsInfo | null;
  key_levels: KeyLevels;
  patterns_detected: string[];
  indicators_read: Record<string, string | number | boolean>;
  reasoning: string;
  invalidation: string;
  warnings: string[];
}

export interface ValidatedTradePlan extends RawTradePlan {
  original_signal: SignalType;
  guardrail_triggered: boolean;
  validation_errors: string[];
}

export interface PositionSizingResult {
  asset_type: AssetType;
  symbol: string;
  account_size: number;
  risk_percent: number;
  risk_amount: number;
  position_size: number | null;
  whole_units: number | null;
  unit_label: string;
  notional_value: number | null;
  stop_distance_price: number | null;
  stop_distance_percent: number | null;
  tp_distances_price: number[];
  pip_size: number | null;
  stop_distance_pips: number | null;
  tp_distances_pips: number[];
  pip_value_per_standard_lot: number | null;
  forex_lots: number | null;
  notes: string[];
}

export interface ChartImageInput {
  data: Uint8Array;
  mimeType: string;
  timeframe: string;
  filename: string;
}

export interface AnalysisContext {
  assetType: AssetType;
  symbol: string;
  timeframes: string[];
  accountSize: number;
  riskPercent: number;
  minRr: number;
}
