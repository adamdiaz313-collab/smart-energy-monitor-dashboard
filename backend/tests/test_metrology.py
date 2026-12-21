from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("ENERGY_MONITOR_SEED_HISTORY", "0")

from app.main import create_app  # noqa: E402
from app.metrology import percent_error  # noqa: E402


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            str(tmp_path / "metrology-test.db"),
            seed_history=False,
        )
    )


def register_meter(client: TestClient) -> None:
    device = client.post(
        "/api/devices",
        json={
            "device_id": "meter-test",
            "display_name": "Test Meter",
            "location": "Calibration bench",
            "cost_per_kwh": 0.2,
            "low_voltage_threshold": 110,
            "high_voltage_threshold": 130,
            "high_current_threshold": 20,
            "low_power_factor_threshold": 0.85,
            "missing_sequence_threshold": 1,
            "stale_after_seconds": 120,
        },
    )
    assert device.status_code == 201
    calibration = client.post(
        "/api/calibration-profiles",
        json={
            "calibration_id": "CAL-TEST-001",
            "device_id": "meter-test",
            "calibration_date": "2026-06-13T12:00:00Z",
            "voltage_gain_correction": 1.0,
            "current_gain_correction": 1.0,
            "phase_correction_degrees": 0.0,
            "power_gain_correction": 1.0,
            "temperature_compensation_notes": "Bench ambient",
            "reference_instrument_notes": "Reference analyzer",
            "operator_notes": "Automated test profile",
            "active_or_retired_status": "active",
        },
    )
    assert calibration.status_code == 201


def reading_payload(
    *,
    sequence: int = 1,
    timestamp: str = "2026-06-13T15:00:00Z",
    import_energy_wh: float = 100.0,
) -> dict[str, object]:
    return {
        "device_id": "meter-test",
        "sequence": sequence,
        "timestamp": timestamp,
        "voltage_rms": 120.0,
        "current_rms": 8.0,
        "active_power_w": 940.8,
        "reactive_power_var": 191.04,
        "apparent_power_va": 960.0,
        "power_factor": 0.98,
        "frequency_hz": 60.0,
        "import_energy_wh": import_energy_wh,
        "export_energy_wh": 0.0,
        "calibration_id": "CAL-TEST-001",
        "firmware_version": "1.0.0",
    }


def test_valid_meter_reading_submission(client: TestClient) -> None:
    register_meter(client)

    response = client.post("/api/meter-readings", json=reading_payload())

    assert response.status_code == 201
    assert response.json()["device_id"] == "meter-test"
    assert response.json()["interval_import_energy_wh"] == 0


def test_invalid_meter_reading_rejection(client: TestClient) -> None:
    register_meter(client)
    payload = reading_payload()
    payload["power_factor"] = 1.2

    response = client.post("/api/meter-readings", json=payload)

    assert response.status_code == 422


def test_duplicate_sequence_detection_creates_audit_event(
    client: TestClient,
) -> None:
    register_meter(client)
    assert client.post(
        "/api/meter-readings", json=reading_payload()
    ).status_code == 201

    duplicate = client.post(
        "/api/meter-readings",
        json=reading_payload(import_energy_wh=101),
    )
    audit = client.get(
        "/api/audit-log?event_type=duplicate_sequence_detected"
    ).json()

    assert duplicate.status_code == 409
    assert len(audit) == 1


def test_missing_sequence_detection(client: TestClient) -> None:
    register_meter(client)
    client.post("/api/meter-readings", json=reading_payload())

    response = client.post(
        "/api/meter-readings",
        json=reading_payload(
            sequence=3,
            timestamp="2026-06-13T15:00:02Z",
            import_energy_wh=101,
        ),
    )
    audit = client.get(
        "/api/audit-log?event_type=missing_sequence_detected"
    ).json()

    assert response.status_code == 201
    assert "1 missing" in audit[0]["message"]


def test_meter_reset_detection(client: TestClient) -> None:
    register_meter(client)
    client.post(
        "/api/meter-readings",
        json=reading_payload(import_energy_wh=1000),
    )

    response = client.post(
        "/api/meter-readings",
        json=reading_payload(
            sequence=2,
            timestamp="2026-06-13T15:00:02Z",
            import_energy_wh=2,
        ),
    )
    audit = client.get(
        "/api/audit-log?event_type=meter_reset_detected"
    ).json()

    assert response.status_code == 201
    assert response.json()["interval_import_energy_wh"] == 0
    assert len(audit) == 1


def test_interval_energy_uses_cumulative_register_delta(
    client: TestClient,
) -> None:
    register_meter(client)
    client.post(
        "/api/meter-readings",
        json=reading_payload(import_energy_wh=100),
    )

    response = client.post(
        "/api/meter-readings",
        json=reading_payload(
            sequence=2,
            timestamp="2026-06-13T15:00:02Z",
            import_energy_wh=101.5,
        ),
    )

    assert response.status_code == 201
    assert response.json()["interval_import_energy_wh"] == pytest.approx(1.5)
    assert response.json()["interval_cost"] == pytest.approx(0.0003)


def test_calibration_profile_creation(client: TestClient) -> None:
    register_meter(client)

    profiles = client.get(
        "/api/calibration-profiles?device_id=meter-test"
    )

    assert profiles.status_code == 200
    assert profiles.json()[0]["calibration_id"] == "CAL-TEST-001"
    assert profiles.json()[0]["active_or_retired_status"] == "active"


def test_validation_percent_error_calculations(client: TestClient) -> None:
    register_meter(client)
    client.post("/api/meter-readings", json=reading_payload())

    response = client.post(
        "/api/validation-tests",
        json={
            "test_name": "Nominal load point",
            "device_id": "meter-test",
            "calibration_id": "CAL-TEST-001",
            "test_date": "2026-06-13T15:05:00Z",
            "accuracy_target_percent": 2.0,
            "reference_measurements": [
                {
                    "timestamp": "2026-06-13T15:00:00Z",
                    "reference_voltage_rms": 118.8,
                    "reference_current_rms": 8.0,
                    "reference_active_power_w": 940.8,
                    "reference_energy_wh": 100.0,
                }
            ],
        },
    )

    assert percent_error(120, 118.8) == pytest.approx(
        1.010101,
        rel=1e-5,
    )
    assert response.status_code == 201
    assert response.json()["results"][0][
        "voltage_error_percent"
    ] == pytest.approx(1.010101, rel=1e-5)
    assert response.json()["result"] == "pass"


def test_audit_log_records_registration_and_accepted_reading(
    client: TestClient,
) -> None:
    register_meter(client)
    client.post("/api/meter-readings", json=reading_payload())

    audit = client.get("/api/audit-log?device_id=meter-test").json()
    event_types = {entry["event_type"] for entry in audit}

    assert "device_registered" in event_types
    assert "calibration_profile_changed" in event_types
    assert "meter_reading_accepted" in event_types


def test_meter_warning_acknowledgement_is_audited(
    client: TestClient,
) -> None:
    register_meter(client)
    payload = reading_payload()
    payload.update(
        {
            "voltage_rms": 140.0,
            "active_power_w": 1097.6,
            "reactive_power_var": 222.88,
            "apparent_power_va": 1120.0,
        }
    )
    assert client.post(
        "/api/meter-readings",
        json=payload,
    ).status_code == 201
    warnings = client.get(
        "/api/meter-warnings?device_id=meter-test&state=active"
    ).json()
    high_voltage = next(
        item for item in warnings if item["warning_type"] == "high_voltage"
    )

    acknowledged = client.post(
        f"/api/meter-warnings/{high_voltage['id']}/acknowledge"
    )
    audit = client.get(
        "/api/audit-log?event_type=warning_acknowledged"
    ).json()

    assert acknowledged.status_code == 200
    assert acknowledged.json()["state"] == "acknowledged"
    assert audit[0]["device_id"] == "meter-test"


def test_duplicate_then_gap_preserves_energy_baseline(client: TestClient) -> None:
    register_meter(client)
    endpoint = "/api/meter-readings"
    assert client.post(endpoint, json=reading_payload()).status_code == 201
    # A rejected retransmission must never become the next register baseline.
    duplicate = client.post(endpoint, json=reading_payload(import_energy_wh=101))
    assert duplicate.status_code == 409
    next_reading = reading_payload(
        sequence=3, timestamp="2026-06-13T15:00:02Z", import_energy_wh=101.5,
    )
    accepted = client.post(endpoint, json=next_reading)
    assert accepted.status_code == 201
    assert accepted.json()["interval_import_energy_wh"] == pytest.approx(1.5)
    for event in ("duplicate_sequence_detected", "missing_sequence_detected"):
        audit = client.get("/api/audit-log", params={"event_type": event})
        assert audit.status_code == 200
        assert len(audit.json()) == 1
