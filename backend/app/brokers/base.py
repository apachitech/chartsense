"""Abstract broker adapter interface for paper/demo/live execution."""

from abc import ABC, abstractmethod

from app.schemas import (
    BrokerPosition,
    BrokerQuote,
    BrokerStatus,
    OrderExecuteRequest,
)


class BrokerError(RuntimeError):
    """Raised when a broker operation fails."""


class BrokerAdapter(ABC):
    name: str = "base"

    @abstractmethod
    def get_status(self) -> BrokerStatus:
        raise NotImplementedError

    @abstractmethod
    def get_quote(self, symbol: str) -> BrokerQuote:
        raise NotImplementedError

    def get_ohlcv(
        self, symbol: str, timeframe: str, count: int = 60
    ) -> tuple[list[float], list[float], list[float]] | None:
        """Optional broker-native OHLCV bars (highs, lows, closes)."""
        return None

    @abstractmethod
    def get_positions(self) -> list[BrokerPosition]:
        raise NotImplementedError

    @abstractmethod
    def place_order(
        self, req: OrderExecuteRequest, quote: BrokerQuote
    ) -> tuple[int, float]:
        """Execute an order and return (ticket, executed_price)."""
        raise NotImplementedError

    @abstractmethod
    def close_position(self, ticket: int) -> dict:
        raise NotImplementedError
