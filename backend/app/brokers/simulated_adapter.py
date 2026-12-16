"""Built-in simulated MT5 demo broker adapter (including Deriv Synthetic specs)."""

import threading

from app.brokers.base import BrokerAdapter, BrokerError
from app.schemas import (
    BrokerPosition,
    BrokerQuote,
    BrokerStatus,
    OrderExecuteRequest,
)
from app.services.deriv import expand_deriv_alias

# (bid, ask, digits, vol_min, vol_step, tick_size, tick_value)
DEFAULT_SPECS: dict[str, tuple[float, float, int, float, float, float | None, float | None]] = {
    "EURUSD": (1.0849, 1.0851, 5, 0.01, 0.01, 0.00001, 1.0),
    "GBPUSD": (1.2698, 1.2700, 5, 0.01, 0.01, 0.00001, 1.0),
    "USDJPY": (153.40, 153.42, 3, 0.01, 0.01, 0.001, 0.65),
    "EURJPY": (166.45, 166.48, 3, 0.01, 0.01, 0.001, 0.65),
    "BTCUSDT": (63740.0, 63760.0, 2, 0.01, 0.01, None, None),
    "ETHUSDT": (3298.0, 3302.0, 2, 0.01, 0.01, None, None),
    "AAPL": (224.45, 224.55, 2, 0.1, 0.1, None, None),
    "US100": (20448.0, 20452.0, 2, 0.01, 0.01, None, None),
    "XAUUSD": (2641.5, 2642.5, 2, 0.01, 0.01, 0.01, 1.0),
    # Deriv Synthetic Indices (realistic contract specs)
    "Volatility 75 Index": (118200.0, 118245.0, 2, 0.001, 0.001, 0.01, 0.01),
    "Volatility 100 (1s) Index": (1540.20, 1540.65, 2, 0.5, 0.01, 0.01, 0.01),
    "Volatility 100 Index": (1520.00, 1520.50, 2, 0.5, 0.01, 0.01, 0.01),
    "Boom 1000 Index": (14250.10, 14251.40, 2, 0.2, 0.01, 0.01, 0.01),
    "Crash 1000 Index": (6850.20, 6851.30, 2, 0.2, 0.01, 0.01, 0.01),
    "Step Index": (8450.0, 8450.2, 1, 0.1, 0.1, 0.1, 1.0),
    "Jump 25 Index": (45210.0, 45218.0, 2, 0.01, 0.01, 0.01, 0.01),
}

_LOWER_SPEC_LOOKUP = {k.lower(): (k, v) for k, v in DEFAULT_SPECS.items()}


class SimulatedMT5BrokerAdapter(BrokerAdapter):
    name = "simulated"

    def __init__(self, initial_balance: float = 10000.0) -> None:
        self._lock = threading.Lock()
        self._balance = initial_balance
        self._daily_pnl = 0.0
        self._next_ticket = 100001
        self._positions: dict[int, BrokerPosition] = {}
        self._custom_quotes: dict[str, tuple[float, float, int]] = {}

    def seed_quote(
        self, symbol: str, bid: float, ask: float, digits: int = 5
    ) -> None:
        with self._lock:
            self._custom_quotes[symbol.strip().lower()] = (bid, ask, digits)

    def set_daily_pnl(self, daily_pnl: float) -> None:
        with self._lock:
            self._daily_pnl = daily_pnl

    def reset(self, initial_balance: float = 10000.0) -> None:
        with self._lock:
            self._balance = initial_balance
            self._daily_pnl = 0.0
            self._next_ticket = 100001
            self._positions.clear()
            self._custom_quotes.clear()

    def get_status(self) -> BrokerStatus:
        with self._lock:
            floating = sum(p.profit for p in self._positions.values())
            return BrokerStatus(
                broker_name="simulated",
                connected=True,
                account_mode="SIMULATED",
                login=9990001,
                server="ChartSense-Simulated-MT5-Demo",
                currency="USD",
                balance=round(self._balance, 2),
                equity=round(self._balance + floating, 2),
                margin_free=round(self._balance + floating, 2),
                daily_pnl=round(self._daily_pnl + floating, 2),
                open_positions_count=len(self._positions),
                live_execution_enabled=False,
            )

    def get_quote(self, symbol: str) -> BrokerQuote:
        raw = symbol.strip()
        candidates = [raw, *expand_deriv_alias(raw)]

        with self._lock:
            for cand in candidates:
                key = cand.lower()
                if key in self._custom_quotes:
                    bid, ask, digits = self._custom_quotes[key]
                    point = 10 ** (-digits)
                    return BrokerQuote(
                        symbol=raw,
                        broker_symbol=cand,
                        bid=bid,
                        ask=ask,
                        spread_points=round((ask - bid) / point, 1),
                        digits=digits,
                    )

        for cand in candidates:
            hit = _LOWER_SPEC_LOOKUP.get(cand.lower())
            if hit is not None:
                canonical, (bid, ask, digits, vmin, vstep, tsize, tval) = hit
                point = 10 ** (-digits)
                return BrokerQuote(
                    symbol=raw,
                    broker_symbol=canonical,
                    bid=bid,
                    ask=ask,
                    spread_points=round((ask - bid) / point, 1),
                    digits=digits,
                    volume_min=vmin,
                    volume_max=100.0,
                    volume_step=vstep,
                    tick_size=tsize,
                    tick_value=tval,
                )

        return BrokerQuote(
            symbol=raw,
            broker_symbol=raw.upper(),
            bid=100.0,
            ask=100.05,
            spread_points=5.0,
            digits=2,
        )

    def get_positions(self) -> list[BrokerPosition]:
        with self._lock:
            return list(self._positions.values())

    def place_order(
        self, req: OrderExecuteRequest, quote: BrokerQuote
    ) -> tuple[int, float]:
        with self._lock:
            ticket = self._next_ticket
            self._next_ticket += 1
            exec_price = (
                (quote.ask if req.side == "BUY" else quote.bid)
                if req.order_type == "market"
                else req.entry_price
            )
            self._positions[ticket] = BrokerPosition(
                ticket=ticket,
                symbol=quote.broker_symbol or req.symbol.strip(),
                side=req.side,  # type: ignore[arg-type]
                volume=round(req.volume, 4),
                open_price=exec_price,
                current_price=exec_price,
                stop_loss=req.stop_loss,
                take_profit=req.take_profit,
                profit=0.0,
                comment=f"ChartSense ({req.order_type})",
            )
            return ticket, exec_price

    def close_position(self, ticket: int) -> dict:
        with self._lock:
            pos = self._positions.pop(ticket, None)
            if pos is None:
                raise BrokerError(f"Simulated position ticket #{ticket} not found.")
            return {
                "closed": True,
                "ticket": ticket,
                "close_price": pos.current_price,
            }
