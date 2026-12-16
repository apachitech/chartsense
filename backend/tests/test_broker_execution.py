"""Tests for MT5 broker execution safety guardrails, idempotency, and audit log."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.brokers import get_simulated_broker
from app.brokers.base import BrokerAdapter
from app.config import Settings
from app.database import Base, get_db
from app.main import app
from app.routers import broker as broker_router
from app.schemas import BrokerPosition, BrokerQuote, BrokerStatus, OrderExecuteRequest


class FakeLiveMT5Broker(BrokerAdapter):
    name = "mt5"

    def get_status(self) -> BrokerStatus:
        return BrokerStatus(
            broker_name="mt5",
            connected=True,
            account_mode="LIVE",
            login=123456,
            server="Live-Server",
            currency="USD",
            balance=10000.0,
            equity=10000.0,
            margin_free=10000.0,
            daily_pnl=0.0,
            open_positions_count=0,
            live_execution_enabled=False,
        )

    def get_quote(self, symbol: str) -> BrokerQuote:
        return BrokerQuote(
            symbol=symbol,
            broker_symbol=symbol,
            bid=1.0849,
            ask=1.0851,
            spread_points=2.0,
            digits=5,
        )

    def get_positions(self) -> list[BrokerPosition]:
        return []

    def place_order(self, req: OrderExecuteRequest, quote: BrokerQuote) -> tuple[int, float]:
        raise AssertionError("LIVE order should never reach place_order when locked!")

    def close_position(self, ticket: int) -> dict:
        return {"closed": True, "ticket": ticket}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_broker.db"
    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    sim = get_simulated_broker()
    sim.reset(10000.0)
    monkeypatch.setattr(broker_router, "_active_broker", lambda _db: sim)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


def _order_payload(**overrides) -> dict:
    data = {
        "symbol": "EURUSD",
        "asset_type": "forex",
        "side": "BUY",
        "order_type": "market",
        "volume": 0.33,
        "entry_price": 1.0851,
        "stop_loss": 1.0820,
        "take_profit": 1.0910,
        "risk_percent": 1.0,
        "confirmed_by_user": True,
        "idempotency_key": "test-key-1",
    }
    data.update(overrides)
    return data


def test_simulated_execute_and_close_roundtrip(client: TestClient) -> None:
    st = client.get("/api/broker/status")
    assert st.status_code == 200
    assert st.json()["account_mode"] == "SIMULATED"

    exec_resp = client.post("/api/broker/execute", json=_order_payload())
    assert exec_resp.status_code == 200, exec_resp.text
    order = exec_resp.json()
    assert order["status"] == "FILLED"
    assert order["ticket"] >= 100001

    # Duplicate idempotency key blocked with 409
    dup_resp = client.post("/api/broker/execute", json=_order_payload())
    assert dup_resp.status_code == 409

    pos_resp = client.get("/api/broker/positions")
    assert pos_resp.status_code == 200
    assert len(pos_resp.json()) == 1

    close_resp = client.post(f"/api/broker/positions/{order['ticket']}/close")
    assert close_resp.status_code == 200
    assert close_resp.json()["closed"] is True

    orders_resp = client.get("/api/broker/orders")
    assert orders_resp.status_code == 200
    assert orders_resp.json()[0]["status"] == "CLOSED"


def test_unconfirmed_order_is_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/broker/execute",
        json=_order_payload(confirmed_by_user=False, idempotency_key="k-unconf"),
    )
    assert resp.status_code == 400
    assert "confirmation" in resp.json()["detail"].lower()


def test_invalid_stop_loss_side_is_rejected(client: TestClient) -> None:
    resp = client.post(
        "/api/broker/execute",
        json=_order_payload(stop_loss=1.0900, idempotency_key="k-bad-sl"),
    )
    assert resp.status_code == 400
    assert "stop_loss" in resp.json()["detail"].lower()


def test_risk_cap_and_max_positions_and_daily_loss_breakers(client: TestClient) -> None:
    # 1. Risk cap exceeded (>2%)
    r1 = client.post(
        "/api/broker/execute",
        json=_order_payload(risk_percent=5.0, idempotency_key="k-risk"),
    )
    assert r1.status_code == 400
    assert "risk" in r1.json()["detail"].lower()

    # 2. Daily loss circuit breaker (-3.5% on $10,000)
    sim = get_simulated_broker()
    sim.set_daily_pnl(-350.0)
    r2 = client.post(
        "/api/broker/execute",
        json=_order_payload(idempotency_key="k-daily"),
    )
    assert r2.status_code == 400
    assert "daily loss" in r2.json()["detail"].lower()

    # 3. Max open positions (default 3)
    sim.set_daily_pnl(0.0)
    for i in range(3):
        ok = client.post(
            "/api/broker/execute",
            json=_order_payload(idempotency_key=f"k-pos-{i}"),
        )
        assert ok.status_code == 200
    r3 = client.post(
        "/api/broker/execute",
        json=_order_payload(idempotency_key="k-pos-4"),
    )
    assert r3.status_code == 400
    assert "max_open_positions" in r3.json()["detail"].lower()


def test_slippage_guardrail_rejects_drifted_market_order(client: TestClient) -> None:
    resp = client.post(
        "/api/broker/execute",
        json=_order_payload(
            entry_price=1.0200,
            stop_loss=1.0150,
            take_profit=1.0300,
            idempotency_key="k-slip",
        ),
    )
    assert resp.status_code == 400
    assert "slippage" in resp.json()["detail"].lower() or "drifted" in resp.json()["detail"].lower()


def test_live_mt5_account_blocked_when_allow_live_false(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(broker_router, "_active_broker", lambda _db: FakeLiveMT5Broker())
    resp = client.post(
        "/api/broker/execute",
        json=_order_payload(idempotency_key="k-live-lock"),
    )
    assert resp.status_code == 403
    assert "MT5_ALLOW_LIVE=false" in resp.json()["detail"]


def test_settings_empty_mt5_login_coerced_to_none() -> None:
    assert Settings(mt5_login="", _env_file=None).mt5_login is None
    assert Settings(mt5_login="   ", _env_file=None).mt5_login is None
    assert Settings(mt5_login="123456", _env_file=None).mt5_login == 123456
