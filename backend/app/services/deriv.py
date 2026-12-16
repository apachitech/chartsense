"""Deriv MT5 symbol detection, alias expansion, and risk helpers."""

import re

DERIV_ALIAS_MAP: dict[str, list[str]] = {
    "V10": ["Volatility 10 Index", "Volatility 10 (1s) Index"],
    "V25": ["Volatility 25 Index", "Volatility 25 (1s) Index"],
    "V50": ["Volatility 50 Index", "Volatility 50 (1s) Index"],
    "V75": ["Volatility 75 Index", "Volatility 75 (1s) Index"],
    "V100": ["Volatility 100 Index", "Volatility 100 (1s) Index"],
    "V101S": ["Volatility 10 (1s) Index"],
    "V251S": ["Volatility 25 (1s) Index"],
    "V501S": ["Volatility 50 (1s) Index"],
    "V751S": ["Volatility 75 (1s) Index"],
    "V1001S": ["Volatility 100 (1s) Index"],
    "BOOM300": ["Boom 300 Index"],
    "BOOM500": ["Boom 500 Index"],
    "BOOM1000": ["Boom 1000 Index"],
    "CRASH300": ["Crash 300 Index"],
    "CRASH500": ["Crash 500 Index"],
    "CRASH1000": ["Crash 1000 Index"],
    "STEP": ["Step Index"],
    "STEPINDEX": ["Step Index"],
    "JUMP10": ["Jump 10 Index"],
    "JUMP25": ["Jump 25 Index"],
    "JUMP50": ["Jump 50 Index"],
    "JUMP75": ["Jump 75 Index"],
    "JUMP100": ["Jump 100 Index"],
    "RB100": ["Range Break 100 Index"],
    "RB200": ["Range Break 200 Index"],
}


def _compact(symbol: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", (symbol or "").upper())


def expand_deriv_alias(symbol: str) -> list[str]:
    compact = _compact(symbol)
    return list(DERIV_ALIAS_MAP.get(compact, []))


def is_deriv_synthetic(symbol: str) -> bool:
    upper = (symbol or "").upper().strip()
    compact = _compact(symbol)
    if compact in DERIV_ALIAS_MAP:
        return True
    keywords = (
        "VOLATILITY",
        "BOOM",
        "CRASH",
        "STEP INDEX",
        "JUMP ",
        "RANGE BREAK",
        "BEAR MARKET",
        "BULL MARKET",
        "DEX ",
        "DRIFT SWITCH",
    )
    return any(k in upper for k in keywords)


def is_boom_or_crash(symbol: str) -> bool:
    upper = (symbol or "").upper()
    return "BOOM" in upper or "CRASH" in upper
