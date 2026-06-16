from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    default_cost_per_kwh REAL NOT NULL,
    default_current_threshold REAL NOT NULL,
    default_power_threshold_w REAL NOT NULL,
    default_power_factor_threshold REAL NOT NULL,
    warning_consecutive_readings INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS simulation_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    status TEXT NOT NULL,
    mode TEXT NOT NULL,
    speed_multiplier REAL NOT NULL,
    simulated_time TEXT NOT NULL,
    last_tick_real TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS circuits (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    nominal_voltage REAL NOT NULL,
    base_current REAL NOT NULL,
    power_factor REAL NOT NULL,
    current_threshold REAL NOT NULL,
    power_threshold_w REAL NOT NULL,
    power_factor_threshold REAL NOT NULL,
    cost_per_kwh REAL NOT NULL,
    cumulative_energy_kwh REAL NOT NULL DEFAULT 0,
    cumulative_cost REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS readings (
    id TEXT PRIMARY KEY,
    circuit_id TEXT NOT NULL REFERENCES circuits(id) ON DELETE CASCADE,
    load_name TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    received_at TEXT NOT NULL,
    voltage REAL NOT NULL,
    current REAL NOT NULL,
    real_power_w REAL NOT NULL,
    apparent_power_va REAL NOT NULL,
    power_factor REAL NOT NULL,
    interval_seconds REAL NOT NULL,
    energy_increment_kwh REAL NOT NULL,
    cost_increment REAL NOT NULL,
    energy_kwh REAL NOT NULL,
    estimated_cost REAL NOT NULL,
    source TEXT NOT NULL,
    overload_warning INTEGER NOT NULL,
    current_warning INTEGER NOT NULL,
    power_warning INTEGER NOT NULL,
    low_power_factor_warning INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_readings_timestamp
ON readings(timestamp);

CREATE INDEX IF NOT EXISTS idx_readings_circuit_timestamp
ON readings(circuit_id, timestamp);

CREATE TABLE IF NOT EXISTS warnings (
    id TEXT PRIMARY KEY,
    circuit_id TEXT NOT NULL REFERENCES circuits(id) ON DELETE CASCADE,
    circuit_name TEXT NOT NULL,
    reading_id TEXT,
    warning_type TEXT NOT NULL,
    state TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    measured_value REAL NOT NULL,
    threshold_value REAL NOT NULL,
    triggered_at TEXT NOT NULL,
    acknowledged_at TEXT,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_warnings_state
ON warnings(state, triggered_at);

CREATE INDEX IF NOT EXISTS idx_warnings_circuit
ON warnings(circuit_id, triggered_at);

CREATE TABLE IF NOT EXISTS warning_counters (
    circuit_id TEXT NOT NULL REFERENCES circuits(id) ON DELETE CASCADE,
    warning_type TEXT NOT NULL,
    bad_count INTEGER NOT NULL DEFAULT 0,
    warning_id TEXT,
    PRIMARY KEY (circuit_id, warning_type)
);

CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    registered_at TEXT NOT NULL,
    last_seen_at TEXT,
    latest_sequence INTEGER,
    latest_import_energy_wh REAL,
    latest_export_energy_wh REAL,
    latest_firmware_version TEXT,
    latest_calibration_id TEXT,
    register_max_wh REAL,
    cost_per_kwh REAL NOT NULL DEFAULT 0.18,
    low_voltage_threshold REAL NOT NULL DEFAULT 108,
    high_voltage_threshold REAL NOT NULL DEFAULT 132,
    high_current_threshold REAL NOT NULL DEFAULT 15,
    low_power_factor_threshold REAL NOT NULL DEFAULT 0.85,
    missing_sequence_threshold INTEGER NOT NULL DEFAULT 1,
    stale_after_seconds INTEGER NOT NULL DEFAULT 120
);

CREATE TABLE IF NOT EXISTS calibration_profiles (
    calibration_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(device_id),
    calibration_date TEXT NOT NULL,
    voltage_gain_correction REAL NOT NULL,
    current_gain_correction REAL NOT NULL,
    phase_correction_degrees REAL NOT NULL,
    power_gain_correction REAL NOT NULL,
    temperature_compensation_notes TEXT NOT NULL DEFAULT '',
    reference_instrument_notes TEXT NOT NULL DEFAULT '',
    operator_notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_calibration_device
ON calibration_profiles(device_id, calibration_date);

CREATE TABLE IF NOT EXISTS meter_readings (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(device_id),
    sequence INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    received_at TEXT NOT NULL,
    voltage_rms REAL NOT NULL,
    current_rms REAL NOT NULL,
    active_power_w REAL NOT NULL,
    reactive_power_var REAL NOT NULL,
    apparent_power_va REAL NOT NULL,
    power_factor REAL NOT NULL,
    frequency_hz REAL NOT NULL,
    import_energy_wh REAL NOT NULL,
    export_energy_wh REAL NOT NULL,
    interval_import_energy_wh REAL NOT NULL,
    interval_export_energy_wh REAL NOT NULL,
    interval_cost REAL NOT NULL,
    cumulative_cost REAL NOT NULL,
    calibration_id TEXT NOT NULL REFERENCES calibration_profiles(calibration_id),
    firmware_version TEXT NOT NULL,
    UNIQUE(device_id, sequence)
);

CREATE INDEX IF NOT EXISTS idx_meter_readings_device_time
ON meter_readings(device_id, timestamp);

CREATE TABLE IF NOT EXISTS audit_log (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    device_id TEXT,
    event_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    related_reading_id TEXT REFERENCES meter_readings(id)
);

CREATE INDEX IF NOT EXISTS idx_audit_device_time
ON audit_log(device_id, timestamp);

CREATE INDEX IF NOT EXISTS idx_audit_event_time
ON audit_log(event_type, timestamp);

CREATE TABLE IF NOT EXISTS meter_warnings (
    id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES devices(device_id),
    reading_id TEXT REFERENCES meter_readings(id),
    warning_type TEXT NOT NULL,
    state TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    measured_value REAL,
    threshold_value REAL,
    triggered_at TEXT NOT NULL,
    acknowledged_at TEXT,
    resolved_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_meter_warnings_device_state
ON meter_warnings(device_id, state, triggered_at);

CREATE TABLE IF NOT EXISTS validation_tests (
    id TEXT PRIMARY KEY,
    test_name TEXT NOT NULL,
    device_id TEXT NOT NULL REFERENCES devices(device_id),
    calibration_id TEXT NOT NULL REFERENCES calibration_profiles(calibration_id),
    test_date TEXT NOT NULL,
    accuracy_target_percent REAL NOT NULL,
    sample_count INTEGER NOT NULL DEFAULT 0,
    mean_error_percent REAL NOT NULL DEFAULT 0,
    worst_case_error_percent REAL NOT NULL DEFAULT 0,
    result TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_validation_device_date
ON validation_tests(device_id, test_date);

CREATE TABLE IF NOT EXISTS validation_results (
    id TEXT PRIMARY KEY,
    validation_test_id TEXT NOT NULL
        REFERENCES validation_tests(id) ON DELETE CASCADE,
    meter_reading_id TEXT NOT NULL REFERENCES meter_readings(id),
    timestamp TEXT NOT NULL,
    reference_voltage_rms REAL NOT NULL,
    reference_current_rms REAL NOT NULL,
    reference_active_power_w REAL NOT NULL,
    reference_energy_wh REAL NOT NULL,
    meter_voltage_rms REAL NOT NULL,
    meter_current_rms REAL NOT NULL,
    meter_active_power_w REAL NOT NULL,
    meter_energy_wh REAL NOT NULL,
    voltage_error_percent REAL NOT NULL,
    current_error_percent REAL NOT NULL,
    active_power_error_percent REAL NOT NULL,
    energy_error_percent REAL NOT NULL,
    mean_error_percent REAL NOT NULL,
    result TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_validation_results_test
ON validation_results(validation_test_id, timestamp);
"""


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path,
            timeout=30,
            check_same_thread=False,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def session(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.transaction() as connection:
            connection.executescript(SCHEMA)
