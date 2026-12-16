"""End-to-end tests with 3 sample chart images, multi-timeframe mode, and trade journal."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, get_db
from app.main import app
from app.routers import journal as journal_router
from app.services import analyzer as analyzer_service
from tests.generate_samples import SAMPLES_DIR, generate_all_samples


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(analyzer_service, "UPLOADS_DIR", uploads_dir)
    monkeypatch.setattr(journal_router, "UPLOADS_DIR", uploads_dir)

    db_file = tmp_path / "test_chartsense.db"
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

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture(scope="session", autouse=True)
def ensure_sample_images() -> None:
    generate_all_samples()


def test_sample_1_eurusd_uptrend_buy(client: TestClient) -> None:
    img_path = SAMPLES_DIR / "sample_1_eurusd_uptrend_1h.png"
    with img_path.open("rb") as fh:
        resp = client.post(
            "/api/analyze",
            files=[("files", (img_path.name, fh, "image/png"))],
            data={
                "timeframes": "1H",
                "asset_type": "forex",
                "symbol": "EURUSD",
                "account_size": "10000",
                "risk_percent": "1.0",
                "provider_override": "mock",
            },
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    plan = body["plan"]
    sizing = body["sizing"]

    assert plan["chart_readable"] is True
    assert plan["signal"] == "BUY"
    assert plan["entry_type"] in {"market", "limit_retest", "breakout"}
    assert plan["stop_loss"] < plan["entry"] < plan["take_profit"][0] < plan["take_profit"][1]
    assert plan["risk_reward"] >= 1.5
    assert plan["stop_method"] in {"structure", "atr", "both"}
    assert plan["pips"] == {"stop": 30.0, "tp1": 60.0}
    assert "EMA 20" in plan["indicators_read"]
    assert sizing["stop_distance_pips"] == 30.0
    assert sizing["forex_lots"] == 0.333
    assert "educational" in body["disclaimer"].lower()


def test_sample_2_btcusdt_downtrend_sell(client: TestClient) -> None:
    img_path = SAMPLES_DIR / "sample_2_btcusdt_downtrend_4h.png"
    with img_path.open("rb") as fh:
        resp = client.post(
            "/api/analyze",
            files=[("files", (img_path.name, fh, "image/png"))],
            data={
                "timeframes": "4H",
                "asset_type": "crypto",
                "symbol": "BTCUSDT",
                "account_size": "10000",
                "risk_percent": "1.0",
                "provider_override": "mock",
            },
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    plan = body["plan"]
    sizing = body["sizing"]

    assert plan["chart_readable"] is True
    assert plan["signal"] == "SELL"
    assert plan["stop_method"] == "both"
    assert plan["pips"] is None
    assert plan["take_profit"][1] < plan["take_profit"][0] < plan["entry"] < plan["stop_loss"]
    assert plan["risk_reward"] >= 1.5
    assert sizing["unit_label"] == "coins"
    assert sizing["position_size"] > 0


def test_sample_3_cropped_axis_forces_wait(client: TestClient) -> None:
    img_path = SAMPLES_DIR / "sample_3_cropped_axis_aapl.png"
    with img_path.open("rb") as fh:
        resp = client.post(
            "/api/analyze",
            files=[("files", (img_path.name, fh, "image/png"))],
            data={
                "timeframes": "15M",
                "asset_type": "stocks",
                "symbol": "AAPL",
                "account_size": "25000",
                "risk_percent": "1.0",
                "provider_override": "mock",
            },
        )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    plan = body["plan"]

    assert plan["signal"] == "WAIT"
    assert plan["chart_readable"] is False
    assert plan["entry"] is None
    assert plan["stop_loss"] is None
    assert plan["take_profit"] == []
    assert plan["risk_reward"] is None
    assert plan["pips"] is None
    assert any("axis" in w.lower() or "cropped" in w.lower() for w in plan["warnings"])


def test_multitimeframe_and_journal_outcome_flow(client: TestClient) -> None:
    p1 = SAMPLES_DIR / "sample_1_eurusd_uptrend_1h.png"
    p2 = SAMPLES_DIR / "sample_1_eurusd_uptrend_1h.png"
    with p1.open("rb") as f1, p2.open("rb") as f2:
        resp = client.post(
            "/api/analyze",
            files=[
                ("files", ("eurusd_4h.png", f1, "image/png")),
                ("files", ("eurusd_1h.png", f2, "image/png")),
            ],
            data={
                "timeframes": '["4H", "1H"]',
                "asset_type": "forex",
                "symbol": "EURUSD",
                "account_size": "10000",
                "risk_percent": "1.0",
                "provider_override": "mock",
            },
        )
    assert resp.status_code == 200, resp.text
    created = resp.json()
    assert len(created["images"]) == 2
    assert created["timeframes"] == ["4H", "1H"]

    analysis_id = created["id"]
    patch_resp = client.patch(
        f"/api/journal/{analysis_id}/outcome",
        json={
            "outcome": "WIN",
            "actual_exit_price": 1.0910,
            "outcome_notes": "Hit TP1 cleanly",
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["outcome"] == "WIN"
    assert patched["actual_r"] == 2.0

    stats_resp = client.get("/api/journal/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_analyses"] == 1
    assert stats["wins"] == 1
    assert stats["win_rate"] == 100.0
    assert stats["avg_actual_r"] == 2.0


def test_health_and_spa_serving(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    dist_dir = tmp_path / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    (dist_dir / "index.html").write_text("<html><title>ChartSense</title></html>", encoding="utf-8")

    from app import main as main_mod

    monkeypatch.setattr(main_mod, "FRONTEND_DIST_DIR", dist_dir)

    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert "ChartSense" in root_resp.text

    missing_api = client.get("/api/nonexistent")
    assert missing_api.status_code == 404


def test_gemini_retryable_error_classifier() -> None:
    from app.providers.gemini import _is_retryable_error

    assert _is_retryable_error(RuntimeError("503 This model is currently experiencing high demand."))
    assert _is_retryable_error(RuntimeError("429 RESOURCE_EXHAUSTED"))
    assert not _is_retryable_error(RuntimeError("400 API key not valid"))
