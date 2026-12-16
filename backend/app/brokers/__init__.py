"""Broker factory and singleton state."""

from app.brokers.base import BrokerAdapter
from app.brokers.mt5_adapter import MT5BrokerAdapter
from app.brokers.simulated_adapter import SimulatedMT5BrokerAdapter

_SIMULATED_SINGLETON = SimulatedMT5BrokerAdapter()
_MT5_SINGLETON = MT5BrokerAdapter()


def get_broker_adapter(provider_name: str) -> BrokerAdapter:
    normalized = (provider_name or "simulated").strip().lower()
    if normalized == "mt5":
        return _MT5_SINGLETON
    return _SIMULATED_SINGLETON


def get_simulated_broker() -> SimulatedMT5BrokerAdapter:
    return _SIMULATED_SINGLETON
