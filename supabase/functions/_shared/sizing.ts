import type { AssetType, PositionSizingResult } from "./types.ts";

function cleanSymbol(symbol: string): string {
  return symbol.toUpperCase().replace(/[^A-Z0-9]/g, "");
}

function roundTo(val: number, decimals: number): number {
  const factor = 10 ** decimals;
  return Math.round(val * factor) / factor;
}

export function calculatePositionSizing(params: {
  assetType: AssetType;
  symbol: string;
  accountSize: number;
  riskPercent: number;
  entry: number | null;
  stopLoss: number | null;
  takeProfit: number[];
}): PositionSizingResult {
  const {
    assetType,
    symbol,
    accountSize,
    riskPercent,
    entry,
    stopLoss,
    takeProfit,
  } = params;

  const riskAmount = roundTo(accountSize * (riskPercent / 100), 2);
  const unitLabels: Record<AssetType, string> = {
    forex: "lots",
    crypto: "coins",
    stocks: "shares",
    indices: "contracts",
    commodities: "units",
  };
  const unitLabel = unitLabels[assetType];

  if (
    entry === null ||
    stopLoss === null ||
    !Number.isFinite(entry) ||
    !Number.isFinite(stopLoss) ||
    entry <= 0 ||
    stopLoss <= 0 ||
    entry === stopLoss
  ) {
    return {
      asset_type: assetType,
      symbol: symbol.toUpperCase(),
      account_size: accountSize,
      risk_percent: riskPercent,
      risk_amount: riskAmount,
      position_size: null,
      whole_units: null,
      unit_label: unitLabel,
      notional_value: null,
      stop_distance_price: null,
      stop_distance_percent: null,
      tp_distances_price: [],
      pip_size: null,
      stop_distance_pips: null,
      tp_distances_pips: [],
      pip_value_per_standard_lot: null,
      forex_lots: null,
      notes: [
        "Position size unavailable until valid entry and stop_loss levels are established.",
      ],
    };
  }

  const stopDist = Math.abs(entry - stopLoss);
  const stopPct = roundTo((stopDist / entry) * 100, 3);
  const tpDists = takeProfit
    .filter((tp) => Number.isFinite(tp))
    .map((tp) => roundTo(Math.abs(tp - entry), 6));
  const notes: string[] = [];

  if (assetType === "forex") {
    const sym = cleanSymbol(symbol);
    const isJpy = sym.includes("JPY");
    const pipSize = isJpy ? 0.01 : 0.0001;
    const stopPips = roundTo(stopDist / pipSize, 2);
    const tpPips = tpDists.map((d) => roundTo(d / pipSize, 2));

    let pipValueStdLot: number;
    if (sym.endsWith("USD")) {
      pipValueStdLot = 100_000 * pipSize;
    } else if (sym.startsWith("USD")) {
      pipValueStdLot = (100_000 * pipSize) / entry;
    } else if (isJpy) {
      pipValueStdLot = (100_000 * pipSize) / entry;
      notes.push(
        "Cross-JPY pip value estimated in USD from pair price; confirm live quote rate."
      );
    } else {
      pipValueStdLot = 100_000 * pipSize;
      notes.push(
        "Cross-pair pip value approximated at $10/pip per standard lot; verify quote conversion."
      );
    }

    const lots = riskAmount / (stopPips * pipValueStdLot);
    const units = lots * 100_000;
    const notional = sym.endsWith("USD")
      ? roundTo(units * entry, 2)
      : roundTo(units, 2);

    return {
      asset_type: assetType,
      symbol: symbol.toUpperCase(),
      account_size: accountSize,
      risk_percent: riskPercent,
      risk_amount: riskAmount,
      position_size: roundTo(lots, 3),
      whole_units: Math.round(units),
      unit_label: "lots",
      notional_value: notional,
      stop_distance_price: roundTo(stopDist, 6),
      stop_distance_percent: stopPct,
      tp_distances_price: tpDists,
      pip_size: pipSize,
      stop_distance_pips: stopPips,
      tp_distances_pips: tpPips,
      pip_value_per_standard_lot: roundTo(pipValueStdLot, 4),
      forex_lots: roundTo(lots, 3),
      notes,
    };
  }

  const rawSize = riskAmount / stopDist;

  if (assetType === "crypto") {
    const notional = roundTo(rawSize * entry, 2);
    if (notional > accountSize) {
      notes.push(
        `Notional position ($${notional.toLocaleString("en-US", {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })}) exceeds account size ($${accountSize.toLocaleString("en-US", {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })}), which implies leverage or requires reducing risk %.`
      );
    }
    return {
      asset_type: assetType,
      symbol: symbol.toUpperCase(),
      account_size: accountSize,
      risk_percent: riskPercent,
      risk_amount: riskAmount,
      position_size: roundTo(rawSize, 6),
      whole_units: null,
      unit_label: "coins",
      notional_value: notional,
      stop_distance_price: roundTo(stopDist, 6),
      stop_distance_percent: stopPct,
      tp_distances_price: tpDists,
      pip_size: null,
      stop_distance_pips: null,
      tp_distances_pips: [],
      pip_value_per_standard_lot: null,
      forex_lots: null,
      notes,
    };
  }

  if (assetType === "stocks") {
    const wholeShares = Math.floor(rawSize);
    const notional = roundTo(wholeShares * entry, 2);
    if (wholeShares === 0) {
      notes.push(
        "Risk amount is smaller than 1 share stop distance; 0 whole shares allowed within risk budget."
      );
    }
    if (notional > accountSize) {
      notes.push(
        `Share cost ($${notional.toLocaleString("en-US", {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })}) exceeds cash account size ($${accountSize.toLocaleString("en-US", {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        })}).`
      );
    }
    return {
      asset_type: assetType,
      symbol: symbol.toUpperCase(),
      account_size: accountSize,
      risk_percent: riskPercent,
      risk_amount: riskAmount,
      position_size: roundTo(rawSize, 4),
      whole_units: wholeShares,
      unit_label: "shares",
      notional_value: notional,
      stop_distance_price: roundTo(stopDist, 6),
      stop_distance_percent: stopPct,
      tp_distances_price: tpDists,
      pip_size: null,
      stop_distance_pips: null,
      tp_distances_pips: [],
      pip_value_per_standard_lot: null,
      forex_lots: null,
      notes,
    };
  }

  const wholeContracts = Math.floor(rawSize);
  const notional = roundTo(rawSize * entry, 2);
  return {
    asset_type: assetType,
    symbol: symbol.toUpperCase(),
    account_size: accountSize,
    risk_percent: riskPercent,
    risk_amount: riskAmount,
    position_size: roundTo(rawSize, 4),
    whole_units: wholeContracts,
    unit_label: unitLabel,
    notional_value: notional,
    stop_distance_price: roundTo(stopDist, 6),
    stop_distance_percent: stopPct,
    tp_distances_price: tpDists,
    pip_size: null,
    stop_distance_pips: null,
    tp_distances_pips: [],
    pip_value_per_standard_lot: null,
    forex_lots: null,
    notes,
  };
}
