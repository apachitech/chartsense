"""MetaTrader 5 (MT5) Windows terminal broker adapter with Deriv Synthetic support."""

import re
from datetime import datetime, timezone
from typing import Any

from app.brokers.base import BrokerAdapter, BrokerError
from app.config import get_settings
from app.schemas import (
    BrokerAccountMode,
    BrokerPosition,
    BrokerQuote,
    BrokerStatus,
    OrderExecuteRequest,
)
from app.services.deriv import expand_deriv_alias


def _compact(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


class MT5BrokerAdapter(BrokerAdapter):
    name = "mt5"

    def _mt5(self) -> Any:
        try:
            import MetaTrader5 as mt5  # type: ignore[import-untyped]
        except ImportError as exc:
            raise BrokerError(
                "MetaTrader5 Python package is not installed. Run pip install MetaTrader5."
            ) from exc
        return mt5

    def _ensure_connected(self) -> Any:
        mt5 = self._mt5()
        settings = get_settings()
        kwargs: dict[str, Any] = {}
        if settings.mt5_path:
            kwargs["path"] = settings.mt5_path
        if settings.mt5_login and settings.mt5_password and settings.mt5_server:
            kwargs["login"] = int(settings.mt5_login)
            kwargs["password"] = settings.mt5_password
            kwargs["server"] = settings.mt5_server

        ok = mt5.initialize(**kwargs) if kwargs else mt5.initialize()
        if not ok:
            err = mt5.last_error()
            raise BrokerError(
                f"Failed to connect to MT5 terminal: {err}. "
                "Make sure MetaTrader 5 is open and logged in on Windows (or switch to Simulated MT5 Demo)."
            )
        return mt5

    def _resolve_symbol(self, mt5: Any, symbol: str) -> tuple[str, Any]:
        raw = symbol.strip()
        upper = raw.upper()

        candidates: list[str] = [raw]
        candidates.extend(expand_deriv_alias(raw))
        if upper != raw:
            candidates.append(upper)
        candidates.extend([f"{upper}.a", f"{upper}m", f"{upper}.pro", f"{upper}_SB"])
        if upper.endswith("USDT"):
            base = upper[:-4]
            candidates.extend([f"{base}USD", f"{base}USD.a"])
        if upper == "US100":
            candidates.extend(["USTEC", "NAS100", "NDX", "US Tech 100"])
        if upper == "SPX500":
            candidates.extend(["US500", "SP500", "US 500"])

        # Deduplicate while preserving order
        seen: set[str] = set()
        unique_candidates: list[str] = []
        for c in candidates:
            if c and c not in seen:
                seen.add(c)
                unique_candidates.append(c)

        for cand in unique_candidates:
            info = mt5.symbol_info(cand)
            if info is not None:
                if not info.visible:
                    mt5.symbol_select(cand, True)
                return cand, info

        # Case-insensitive & alphanumeric scan across MT5 symbols (handles Deriv mixed-case names)
        all_syms = mt5.symbols_get() or []
        lower_lookup = {s.name.lower(): s for s in all_syms}
        for cand in unique_candidates:
            hit = lower_lookup.get(cand.lower())
            if hit is not None:
                if not hit.visible:
                    mt5.symbol_select(hit.name, True)
                return hit.name, mt5.symbol_info(hit.name) or hit

        compact_lookup = {_compact(s.name): s for s in all_syms}
        for cand in unique_candidates:
            hit = compact_lookup.get(_compact(cand))
            if hit is not None:
                if not hit.visible:
                    mt5.symbol_select(hit.name, True)
                return hit.name, mt5.symbol_info(hit.name) or hit

        for s in all_syms:
            if s.name.upper().startswith(upper):
                if not s.visible:
                    mt5.symbol_select(s.name, True)
                return s.name, mt5.symbol_info(s.name) or s

        raise BrokerError(f"Symbol '{symbol}' not found in MT5 Market Watch.")

    @staticmethod
    def _resolve_filling_mode(mt5: Any, info: Any) -> int:
        # SYMBOL_FILLING_FOK = 1, SYMBOL_FILLING_IOC = 2
        mask = int(getattr(info, "filling_mode", 0) or 0)
        fok = getattr(mt5, "ORDER_FILLING_FOK", 0)
        ioc = getattr(mt5, "ORDER_FILLING_IOC", 1)
        ret = getattr(mt5, "ORDER_FILLING_RETURN", 2)
        if mask & 1:
            return fok
        if mask & 2:
            return ioc
        return ret

    @staticmethod
    def _normalize_volume(volume: float, info: Any) -> float:
        vmin = float(getattr(info, "volume_min", 0.01) or 0.01)
        vmax = float(getattr(info, "volume_max", 100.0) or 100.0)
        vstep = float(getattr(info, "volume_step", 0.01) or 0.01)
        steps = round(volume / vstep)
        norm = round(steps * vstep, 6)
        return max(vmin, min(vmax, norm))

    def get_status(self) -> BrokerStatus:
        settings = get_settings()
        try:
            mt5 = self._ensure_connected()
            info = mt5.account_info()
            if info is None:
                raise BrokerError("MT5 terminal initialized but no account is logged in.")

            mode_code = getattr(info, "trade_mode", 0)
            account_mode: BrokerAccountMode = (
                "LIVE" if mode_code == 2 else "DEMO"
            )
            positions = mt5.positions_get() or []

            now_utc = datetime.now(timezone.utc)
            day_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
            deals = mt5.history_deals_get(day_start, now_utc) or []
            closed_pnl = sum(float(getattr(d, "profit", 0.0)) for d in deals)
            floating_pnl = sum(float(getattr(p, "profit", 0.0)) for p in positions)

            return BrokerStatus(
                broker_name="mt5",
                connected=True,
                account_mode=account_mode,
                login=int(getattr(info, "login", 0) or 0),
                server=str(getattr(info, "server", "")),
                currency=str(getattr(info, "currency", "USD")),
                balance=round(float(getattr(info, "balance", 0.0)), 2),
                equity=round(float(getattr(info, "equity", 0.0)), 2),
                margin_free=round(float(getattr(info, "margin_free", 0.0)), 2),
                daily_pnl=round(closed_pnl + floating_pnl, 2),
                open_positions_count=len(positions),
                live_execution_enabled=settings.mt5_allow_live,
            )
        except BrokerError as exc:
            return BrokerStatus(
                broker_name="mt5",
                connected=False,
                account_mode="DISCONNECTED",
                live_execution_enabled=settings.mt5_allow_live,
                error=str(exc),
            )

    def get_quote(self, symbol: str) -> BrokerQuote:
        mt5 = self._ensure_connected()
        broker_sym, info = self._resolve_symbol(mt5, symbol)
        tick = mt5.symbol_info_tick(broker_sym)
        if tick is None:
            raise BrokerError(f"No live tick available for '{broker_sym}'.")
        digits = int(getattr(info, "digits", 5) or 5)
        point = float(getattr(info, "point", 10 ** (-digits)) or 10 ** (-digits))
        bid = float(tick.bid)
        ask = float(tick.ask)
        tick_size = float(getattr(info, "trade_tick_size", 0.0) or point)
        tick_value = float(getattr(info, "trade_tick_value", 0.0) or 0.0)
        contract_size = float(getattr(info, "trade_contract_size", 0.0) or 0.0)
        filling_mode = self._resolve_filling_mode(mt5, info)

        return BrokerQuote(
            symbol=symbol.strip(),
            broker_symbol=broker_sym,
            bid=bid,
            ask=ask,
            spread_points=round((ask - bid) / point, 1),
            digits=digits,
            volume_min=float(getattr(info, "volume_min", 0.01) or 0.01),
            volume_max=float(getattr(info, "volume_max", 100.0) or 100.0),
            volume_step=float(getattr(info, "volume_step", 0.01) or 0.01),
            tick_size=tick_size if tick_size > 0 else None,
            tick_value=tick_value if tick_value > 0 else None,
            contract_size=contract_size if contract_size > 0 else None,
            filling_mode=filling_mode,
        )

    def get_ohlcv(
        self, symbol: str, timeframe: str, count: int = 60
    ) -> tuple[list[float], list[float], list[float]] | None:
        try:
            mt5 = self._ensure_connected()
            broker_sym, _info = self._resolve_symbol(mt5, symbol)
            tf_map = {
                "1M": getattr(mt5, "TIMEFRAME_M1", 1),
                "5M": getattr(mt5, "TIMEFRAME_M5", 5),
                "15M": getattr(mt5, "TIMEFRAME_M15", 15),
                "30M": getattr(mt5, "TIMEFRAME_M30", 30),
                "1H": getattr(mt5, "TIMEFRAME_H1", 16385),
                "4H": getattr(mt5, "TIMEFRAME_H4", 16388),
                "1D": getattr(mt5, "TIMEFRAME_D1", 16408),
                "1W": getattr(mt5, "TIMEFRAME_W1", 32769),
            }
            mt5_tf = tf_map.get(timeframe.upper(), tf_map["1H"])
            rates = mt5.copy_rates_from_pos(broker_sym, mt5_tf, 0, count)
            if rates is None or len(rates) < 21:
                return None
            highs = [float(r["high"]) for r in rates]
            lows = [float(r["low"]) for r in rates]
            closes = [float(r["close"]) for r in rates]
            return highs, lows, closes
        except Exception:
            return None

    def get_positions(self) -> list[BrokerPosition]:
        mt5 = self._ensure_connected()
        positions = mt5.positions_get() or []
        out: list[BrokerPosition] = []
        for p in positions:
            side = "BUY" if int(p.type) == 0 else "SELL"
            out.append(
                BrokerPosition(
                    ticket=int(p.ticket),
                    symbol=str(p.symbol),
                    side=side,
                    volume=float(p.volume),
                    open_price=float(p.price_open),
                    current_price=float(p.price_current),
                    stop_loss=float(p.sl) if p.sl else None,
                    take_profit=float(p.tp) if p.tp else None,
                    profit=round(float(p.profit), 2),
                    comment=str(getattr(p, "comment", "")),
                )
            )
        return out

    def place_order(
        self, req: OrderExecuteRequest, quote: BrokerQuote
    ) -> tuple[int, float]:
        mt5 = self._ensure_connected()
        broker_sym, info = self._resolve_symbol(mt5, req.symbol)
        vol = self._normalize_volume(req.volume, info)
        digits = int(getattr(info, "digits", 5) or 5)
        filling = self._resolve_filling_mode(mt5, info)

        if req.order_type == "market":
            order_type = mt5.ORDER_TYPE_BUY if req.side == "BUY" else mt5.ORDER_TYPE_SELL
            price = quote.ask if req.side == "BUY" else quote.bid
            action = mt5.TRADE_ACTION_DEAL
        else:
            order_type = (
                mt5.ORDER_TYPE_BUY_LIMIT if req.side == "BUY" else mt5.ORDER_TYPE_SELL_LIMIT
            )
            price = round(req.entry_price, digits)
            action = mt5.TRADE_ACTION_PENDING

        request_dict: dict[str, Any] = {
            "action": action,
            "symbol": broker_sym,
            "volume": vol,
            "type": order_type,
            "price": price,
            "sl": round(req.stop_loss, digits),
            "deviation": 20,
            "magic": 202612,
            "comment": "ChartSense",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": filling,
        }
        if req.take_profit is not None:
            request_dict["tp"] = round(req.take_profit, digits)

        result = mt5.order_send(request_dict)
        if result is None:
            raise BrokerError(f"MT5 order_send returned None: {mt5.last_error()}")
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            raise BrokerError(
                f"MT5 rejected order (retcode={result.retcode}): {result.comment}"
            )
        ticket = int(result.order or result.deal or 0)
        exec_price = float(result.price or price)
        return ticket, exec_price

    def close_position(self, ticket: int) -> dict:
        mt5 = self._ensure_connected()
        positions = mt5.positions_get(ticket=ticket) or []
        if not positions:
            raise BrokerError(f"Position ticket #{ticket} not found.")
        pos = positions[0]
        info = mt5.symbol_info(pos.symbol)
        filling = self._resolve_filling_mode(mt5, info) if info else getattr(mt5, "ORDER_FILLING_FOK", 0)
        tick = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            raise BrokerError(f"Cannot fetch closing tick for {pos.symbol}.")

        is_buy = int(pos.type) == 0
        close_type = mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY
        price = float(tick.bid if is_buy else tick.ask)

        result = mt5.order_send(
            {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": pos.symbol,
                "volume": float(pos.volume),
                "type": close_type,
                "position": int(pos.ticket),
                "price": price,
                "deviation": 20,
                "magic": 202612,
                "comment": "ChartSense close",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": filling,
            }
        )
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            comment = getattr(result, "comment", mt5.last_error())
            raise BrokerError(f"Failed to close ticket #{ticket}: {comment}")
        return {"closed": True, "ticket": ticket, "close_price": price}
