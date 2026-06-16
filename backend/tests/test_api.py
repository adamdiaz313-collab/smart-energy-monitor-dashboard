import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("ENERGY_MONITOR_SEED_HISTORY", "0")

from app.main import create_app  # noqa: E402
from app.services import calculate_electrical_values, to_iso  # noqa: E402


@pytest.fixture
def database_path(tmp_path: Path) -> Path:
    return tmp_path / "energy-monitor-test.db"


@pytest.fixture
def client(database_path: Path) -> TestClient:
    return TestClient(
        create_app(str(database_path), seed_history=False)
    )


def add_test_circuit(client: TestClient, name: str = "EV Charger") -> dict:
    response = client.post(
        "/api/circuits",
        json={
            "name": name,
            "nominal_voltage": 240,
            "base_current": 16,
            "power_factor": 0.97,
            "current_threshold": 32,
            "power_threshold_w": 8_000,
            "power_factor_threshold": 0.85,
            "cost_per_kwh": 0.2,
        },
    )
    assert response.status_code == 201
    return response.json()


def test_electrical_calculations() -> None:
    result = calculate_electrical_values(
        voltage=120,
        current=10,
        power_factor=0.8,
        interval_hours=2,
        previous_energy_kwh=1.0,
        previous_cost=0.2,
        cost_per_kwh=0.2,
    )

    assert result["apparent_power_va"] == pytest.approx(1200)
    assert result["real_power_w"] == pytest.approx(960)
    assert result["energy_increment_kwh"] == pytest.approx(1.92)
    assert result["energy_kwh"] == pytest.approx(2.92)
    assert result["cost_increment"] == pytest.approx(0.384)
    assert result["estimated_cost"] == pytest.approx(0.584)


def test_sqlite_persists_circuits_readings_and_settings(
    database_path: Path,
) -> None:
    first_client = TestClient(
        create_app(str(database_path), seed_history=False)
    )
    circuit = add_test_circuit(first_client, "Persistent Load")
    settings = {
        "default_cost_per_kwh": 0.24,
        "default_current_threshold": 18,
        "default_power_threshold_w": 2_400,
        "default_power_factor_threshold": 0.88,
        "warning_consecutive_readings": 4,
    }
    assert first_client.put("/api/settings", json=settings).status_code == 200
    measurement = first_client.post(
        "/api/readings",
        json={
            "circuit_id": circuit["id"],
            "timestamp": "2026-06-13T12:00:00Z",
            "voltage": 240,
            "current": 16,
            "power_factor": 0.95,
            "interval_minutes": 15,
        },
    )
    assert measurement.status_code == 201

    restarted_client = TestClient(
        create_app(str(database_path), seed_history=False)
    )
    circuits = restarted_client.get("/api/circuits").json()
    readings = restarted_client.get(
        f"/api/readings?circuit_id={circuit['id']}"
    ).json()

    assert any(item["name"] == "Persistent Load" for item in circuits)
    assert any(item["source"] == "sensor" for item in readings)
    assert restarted_client.get("/api/settings").json() == settings


def test_warning_requires_consecutive_readings_and_tracks_lifecycle(
    client: TestClient,
) -> None:
    circuit = add_test_circuit(client, "Warning Test")
    client.put(
        f"/api/circuits/{circuit['id']}",
        json={
            "current_threshold": 5,
            "power_threshold_w": 500,
            "power_factor_threshold": 0.9,
        },
    )
    base_time = datetime(2026, 6, 13, 10, tzinfo=timezone.utc)

    for offset in range(2):
        response = client.post(
            "/api/readings",
            json={
                "circuit_id": circuit["id"],
                "timestamp": to_iso(base_time + timedelta(minutes=offset)),
                "voltage": 120,
                "current": 8,
                "power_factor": 0.75,
            },
        )
        assert response.status_code == 201
        assert response.json()["overload_warning"] is False

    triggered = client.post(
        "/api/readings",
        json={
            "circuit_id": circuit["id"],
            "timestamp": to_iso(base_time + timedelta(minutes=2)),
            "voltage": 120,
            "current": 8,
            "power_factor": 0.75,
        },
    ).json()
    assert triggered["current_warning"] is True
    assert triggered["power_warning"] is True
    assert triggered["low_power_factor_warning"] is True

    active = client.get(
        f"/api/warnings?state=active&circuit_id={circuit['id']}"
    ).json()
    assert len(active) == 3

    acknowledged = client.post(
        f"/api/warnings/{active[0]['id']}/acknowledge"
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["state"] == "acknowledged"

    client.post(
        "/api/readings",
        json={
            "circuit_id": circuit["id"],
            "timestamp": to_iso(base_time + timedelta(minutes=3)),
            "voltage": 120,
            "current": 1,
            "power_factor": 0.98,
        },
    )
    resolved = client.get(
        f"/api/warnings?state=resolved&circuit_id={circuit['id']}"
    ).json()
    assert len(resolved) == 3


def test_simulation_time_history_analytics_and_csv(
    client: TestClient,
) -> None:
    store = client.app.state.store
    before = client.get("/api/simulation/status").json()
    client.put(
        "/api/simulation/configure",
        json={"mode": "fast", "speed_multiplier": 60},
    )
    client.post("/api/simulation/resume")

    with store.database.transaction() as connection:
        connection.execute(
            "UPDATE simulation_state SET last_tick_real = ? WHERE id = 1",
            (to_iso(datetime.now(timezone.utc) - timedelta(seconds=60)),),
        )

    tick = client.post("/api/simulation/tick")
    assert tick.status_code == 200
    assert len(tick.json()) >= 4
    after = client.get("/api/simulation/status").json()
    elapsed = (
        datetime.fromisoformat(after["simulated_time"])
        - datetime.fromisoformat(before["simulated_time"])
    ).total_seconds()
    assert elapsed >= 3_500

    history = client.get("/api/history?period=daily").json()
    analytics = client.get("/api/analytics").json()
    detail_id = client.get("/api/circuits").json()[0]["id"]
    detail = client.get(f"/api/circuits/{detail_id}/detail")
    export = client.get("/api/readings/export")

    assert history["points"]
    assert analytics["highest_energy_circuit"] is not None
    assert detail.status_code == 200
    assert detail.json()["latest_reading"] is not None
    assert export.status_code == 200
    assert export.text.startswith("timestamp,received_at")

    paused = client.post("/api/simulation/pause").json()
    assert paused["running"] is False
    assert client.post("/api/simulation/tick").json() == []

    reset = client.post("/api/simulation/reset").json()
    assert reset["running"] is False
    assert client.get("/api/warnings").json() == []
    assert client.get("/api/summary").json()["total_energy_kwh"] == 0
