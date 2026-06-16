from __future__ import annotations

import math
import sqlite3
from datetime import datetime, timedelta, timezone
from statistics import fmean
from threading import RLock
from uuid import uuid4

from .database import Database
from .models import (
    AuditLogEntry,
    CalibrationProfile,
    CalibrationProfileCreate,
    CalibrationProfileUpdate,
    Device,
    DeviceCreate,
    DeviceOverview,
    DeviceUpdate,
    MeterDashboardSummary,
    MeterReading,
    MeterReadingCreate,
    MeterWarning,
    MeterWarningState,
    ValidationReport,
    ValidationResult,
    ValidationTestCreate,
    ValidationTestSummary,
)
from .services import from_iso, to_iso, utc_now


class DuplicateSequenceError(ValueError):
    pass


class OutOfOrderSequenceError(ValueError):
    pass


def percent_error(measured: float, reference: float) -> float:
    """Return absolute percent error against a reference measurement."""
    if abs(reference) < 1e-12:
        return 0.0 if abs(measured) < 1e-12 else 100.0
    return abs((measured - reference) / reference) * 100


class MetrologyStore:
    def __init__(self, database_path: str, *, seed_demo: bool = True) -> None:
        self.database = Database(database_path)
        self._lock = RLock()
        if seed_demo:
            self.seed_demo_data()

    def register_device(self, data: DeviceCreate) -> Device:
        now = utc_now()
        with self.database.transaction() as connection:
            existing = connection.execute(
                "SELECT 1 FROM devices WHERE device_id = ?",
                (data.device_id,),
            ).fetchone()
            if existing:
                raise ValueError("Device already exists")
            connection.execute(
                """
                INSERT INTO devices (
                    device_id, display_name, location, status,
                    registered_at, register_max_wh, cost_per_kwh,
                    low_voltage_threshold, high_voltage_threshold,
                    high_current_threshold, low_power_factor_threshold,
                    missing_sequence_threshold, stale_after_seconds
                ) VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.device_id,
                    data.display_name,
                    data.location,
                    to_iso(now),
                    data.register_max_wh,
                    data.cost_per_kwh,
                    data.low_voltage_threshold,
                    data.high_voltage_threshold,
                    data.high_current_threshold,
                    data.low_power_factor_threshold,
                    data.missing_sequence_threshold,
                    data.stale_after_seconds,
                ),
            )
            self._write_audit(
                connection,
                device_id=data.device_id,
                event_type="device_registered",
                severity="info",
                message=f"Device {data.device_id} registered",
                timestamp=now,
            )
        device = self.get_device(data.device_id)
        assert device is not None
        return device

    def list_devices(self) -> list[Device]:
        with self.database.session() as connection:
            rows = connection.execute(
                "SELECT * FROM devices ORDER BY registered_at"
            ).fetchall()
        return [self._device_from_row(row) for row in rows]

    def get_device(self, device_id: str) -> Device | None:
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM devices WHERE device_id = ?",
                (device_id,),
            ).fetchone()
        return self._device_from_row(row) if row else None

    def update_device(
        self,
        device_id: str,
        data: DeviceUpdate,
    ) -> Device | None:
        current = self.get_device(device_id)
        if current is None:
            return None
        updates = data.model_dump(exclude_unset=True, exclude_none=True)
        if not updates:
            return current

        low = updates.get(
            "low_voltage_threshold",
            current.low_voltage_threshold,
        )
        high = updates.get(
            "high_voltage_threshold",
            current.high_voltage_threshold,
        )
        if low >= high:
            raise ValueError(
                "low_voltage_threshold must be below high_voltage_threshold"
            )

        columns = ", ".join(f"{name} = ?" for name in updates)
        with self.database.transaction() as connection:
            connection.execute(
                f"UPDATE devices SET {columns} WHERE device_id = ?",
                [*updates.values(), device_id],
            )
            self._write_audit(
                connection,
                device_id=device_id,
                event_type="device_configuration_changed",
                severity="info",
                message="Device thresholds or metadata were updated",
            )
        return self.get_device(device_id)

    def create_calibration(
        self,
        data: CalibrationProfileCreate,
    ) -> CalibrationProfile:
        if self.get_device(data.device_id) is None:
            raise LookupError("Device not found")
        now = utc_now()
        with self.database.transaction() as connection:
            existing = connection.execute(
                """
                SELECT 1 FROM calibration_profiles
                WHERE calibration_id = ?
                """,
                (data.calibration_id,),
            ).fetchone()
            if existing:
                raise ValueError("Calibration profile already exists")
            if data.active_or_retired_status == "active":
                connection.execute(
                    """
                    UPDATE calibration_profiles
                    SET status = 'retired', updated_at = ?
                    WHERE device_id = ? AND status = 'active'
                    """,
                    (to_iso(now), data.device_id),
                )
            connection.execute(
                """
                INSERT INTO calibration_profiles (
                    calibration_id, device_id, calibration_date,
                    voltage_gain_correction, current_gain_correction,
                    phase_correction_degrees, power_gain_correction,
                    temperature_compensation_notes,
                    reference_instrument_notes, operator_notes,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data.calibration_id,
                    data.device_id,
                    to_iso(data.calibration_date),
                    data.voltage_gain_correction,
                    data.current_gain_correction,
                    data.phase_correction_degrees,
                    data.power_gain_correction,
                    data.temperature_compensation_notes,
                    data.reference_instrument_notes,
                    data.operator_notes,
                    data.active_or_retired_status,
                    to_iso(now),
                    to_iso(now),
                ),
            )
            self._write_audit(
                connection,
                device_id=data.device_id,
                event_type="calibration_profile_changed",
                severity="info",
                message=(
                    f"Calibration profile {data.calibration_id} created "
                    f"with {data.active_or_retired_status} status"
                ),
                timestamp=now,
            )
        profile = self.get_calibration(data.calibration_id)
        assert profile is not None
        return profile

    def list_calibrations(
        self,
        device_id: str | None = None,
    ) -> list[CalibrationProfile]:
        with self.database.session() as connection:
            if device_id:
                rows = connection.execute(
                    """
                    SELECT * FROM calibration_profiles
                    WHERE device_id = ?
                    ORDER BY calibration_date DESC
                    """,
                    (device_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM calibration_profiles
                    ORDER BY calibration_date DESC
                    """
                ).fetchall()
        return [self._calibration_from_row(row) for row in rows]

    def get_calibration(
        self,
        calibration_id: str,
    ) -> CalibrationProfile | None:
        with self.database.session() as connection:
            row = connection.execute(
                """
                SELECT * FROM calibration_profiles
                WHERE calibration_id = ?
                """,
                (calibration_id,),
            ).fetchone()
        return self._calibration_from_row(row) if row else None

    def update_calibration(
        self,
        calibration_id: str,
        data: CalibrationProfileUpdate,
    ) -> CalibrationProfile | None:
        current = self.get_calibration(calibration_id)
        if current is None:
            return None
        updates = data.model_dump(exclude_unset=True, exclude_none=True)
        if not updates:
            return current
        if "active_or_retired_status" in updates:
            updates["status"] = updates.pop("active_or_retired_status")
        if "calibration_date" in updates:
            updates["calibration_date"] = to_iso(updates["calibration_date"])
        now = utc_now()
        updates["updated_at"] = to_iso(now)

        with self.database.transaction() as connection:
            if updates.get("status") == "active":
                connection.execute(
                    """
                    UPDATE calibration_profiles
                    SET status = 'retired', updated_at = ?
                    WHERE device_id = ? AND calibration_id != ?
                    """,
                    (to_iso(now), current.device_id, calibration_id),
                )
            columns = ", ".join(f"{name} = ?" for name in updates)
            connection.execute(
                f"""
                UPDATE calibration_profiles
                SET {columns}
                WHERE calibration_id = ?
                """,
                [*updates.values(), calibration_id],
            )
            self._write_audit(
                connection,
                device_id=current.device_id,
                event_type="calibration_profile_changed",
                severity="info",
                message=f"Calibration profile {calibration_id} updated",
                timestamp=now,
            )
        return self.get_calibration(calibration_id)

    def delete_calibration(self, calibration_id: str) -> bool:
        profile = self.get_calibration(calibration_id)
        if profile is None:
            return False
        with self.database.transaction() as connection:
            used = connection.execute(
                """
                SELECT (
                    SELECT COUNT(*) FROM meter_readings
                    WHERE calibration_id = ?
                ) + (
                    SELECT COUNT(*) FROM validation_tests
                    WHERE calibration_id = ?
                ) AS count
                """,
                (calibration_id, calibration_id),
            ).fetchone()["count"]
            if used:
                raise ValueError(
                    "Calibration profile is referenced by preserved records"
                )
            connection.execute(
                """
                DELETE FROM calibration_profiles
                WHERE calibration_id = ?
                """,
                (calibration_id,),
            )
            self._write_audit(
                connection,
                device_id=profile.device_id,
                event_type="calibration_profile_changed",
                severity="warning",
                message=f"Unused calibration profile {calibration_id} deleted",
            )
        return True

    def submit_reading(self, data: MeterReadingCreate) -> MeterReading:
        with self._lock:
            device = self.get_device(data.device_id)
            if device is None:
                raise LookupError("Device not found")
            calibration = self.get_calibration(data.calibration_id)
            if calibration is None or calibration.device_id != data.device_id:
                raise LookupError(
                    "Calibration profile does not exist for this device"
                )
            if data.timestamp > utc_now() + timedelta(minutes=5):
                raise ValueError(
                    "Reading timestamp cannot be more than five minutes ahead"
                )

            with self.database.session() as connection:
                duplicate = connection.execute(
                    """
                    SELECT id FROM meter_readings
                    WHERE device_id = ? AND sequence = ?
                    """,
                    (data.device_id, data.sequence),
                ).fetchone()
            if duplicate:
                with self.database.transaction() as connection:
                    self._write_audit(
                        connection,
                        device_id=data.device_id,
                        event_type="duplicate_sequence_detected",
                        severity="warning",
                        message=(
                            f"Duplicate sequence {data.sequence} rejected"
                        ),
                    )
                raise DuplicateSequenceError(
                    f"Sequence {data.sequence} already exists"
                )

            with self.database.session() as connection:
                previous = connection.execute(
                    """
                    SELECT * FROM meter_readings
                    WHERE device_id = ?
                    ORDER BY sequence DESC
                    LIMIT 1
                    """,
                    (data.device_id,),
                ).fetchone()

            if previous and data.sequence < previous["sequence"]:
                with self.database.transaction() as connection:
                    self._write_audit(
                        connection,
                        device_id=data.device_id,
                        event_type="out_of_order_sequence_detected",
                        severity="warning",
                        message=(
                            f"Out-of-order sequence {data.sequence} rejected; "
                            f"latest is {previous['sequence']}"
                        ),
                    )
                raise OutOfOrderSequenceError(
                    "Sequence is older than the latest accepted reading"
                )

            reading_id = str(uuid4())
            received_at = utc_now()
            previous_cost = previous["cumulative_cost"] if previous else 0.0
            interval_import, import_event = self._register_delta(
                previous["import_energy_wh"] if previous else None,
                data.import_energy_wh,
                device.register_max_wh,
            )
            interval_export, export_event = self._register_delta(
                previous["export_energy_wh"] if previous else None,
                data.export_energy_wh,
                device.register_max_wh,
            )
            interval_cost = interval_import / 1000 * device.cost_per_kwh
            cumulative_cost = previous_cost + interval_cost
            event_records: list[tuple[str, str, str]] = []

            if previous:
                missing_count = data.sequence - previous["sequence"] - 1
                if missing_count >= device.missing_sequence_threshold:
                    event_records.append(
                        (
                            "missing_sequence_detected",
                            "warning",
                            (
                                f"Detected {missing_count} missing sequence "
                                f"number(s) before {data.sequence}"
                            ),
                        )
                    )
                if import_event == "reset" or export_event == "reset":
                    event_records.append(
                        (
                            "meter_reset_detected",
                            "critical",
                            "Cumulative energy register dropped unexpectedly",
                        )
                    )
                if import_event == "rollover" or export_event == "rollover":
                    event_records.append(
                        (
                            "register_rollover_detected",
                            "info",
                            "Configured cumulative energy register rolled over",
                        )
                    )
                if previous["firmware_version"] != data.firmware_version:
                    event_records.append(
                        (
                            "firmware_version_changed",
                            "warning",
                            (
                                "Firmware changed from "
                                f"{previous['firmware_version']} to "
                                f"{data.firmware_version}"
                            ),
                        )
                    )
                if previous["calibration_id"] != data.calibration_id:
                    event_records.append(
                        (
                            "calibration_id_changed",
                            "warning",
                            (
                                "Reading calibration changed from "
                                f"{previous['calibration_id']} to "
                                f"{data.calibration_id}"
                            ),
                        )
                    )

            active_calibration = next(
                (
                    profile.calibration_id
                    for profile in self.list_calibrations(data.device_id)
                    if profile.active_or_retired_status == "active"
                ),
                None,
            )
            calibration_mismatch = (
                calibration.active_or_retired_status != "active"
                or active_calibration != data.calibration_id
            )

            with self.database.transaction() as connection:
                connection.execute(
                    """
                    INSERT INTO meter_readings (
                        id, device_id, sequence, timestamp, received_at,
                        voltage_rms, current_rms, active_power_w,
                        reactive_power_var, apparent_power_va, power_factor,
                        frequency_hz, import_energy_wh, export_energy_wh,
                        interval_import_energy_wh,
                        interval_export_energy_wh, interval_cost,
                        cumulative_cost, calibration_id, firmware_version
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?
                    )
                    """,
                    (
                        reading_id,
                        data.device_id,
                        data.sequence,
                        to_iso(data.timestamp),
                        to_iso(received_at),
                        data.voltage_rms,
                        data.current_rms,
                        data.active_power_w,
                        data.reactive_power_var,
                        data.apparent_power_va,
                        data.power_factor,
                        data.frequency_hz,
                        data.import_energy_wh,
                        data.export_energy_wh,
                        interval_import,
                        interval_export,
                        interval_cost,
                        cumulative_cost,
                        data.calibration_id,
                        data.firmware_version,
                    ),
                )
                connection.execute(
                    """
                    UPDATE devices SET
                        last_seen_at = ?,
                        latest_sequence = ?,
                        latest_import_energy_wh = ?,
                        latest_export_energy_wh = ?,
                        latest_firmware_version = ?,
                        latest_calibration_id = ?
                    WHERE device_id = ?
                    """,
                    (
                        to_iso(received_at),
                        data.sequence,
                        data.import_energy_wh,
                        data.export_energy_wh,
                        data.firmware_version,
                        data.calibration_id,
                        data.device_id,
                    ),
                )

                for event_type, severity, message in event_records:
                    self._write_audit(
                        connection,
                        device_id=data.device_id,
                        event_type=event_type,
                        severity=severity,
                        message=message,
                        related_reading_id=reading_id,
                        timestamp=received_at,
                    )
                self._write_audit(
                    connection,
                    device_id=data.device_id,
                    event_type="meter_reading_accepted",
                    severity="info",
                    message=(
                        f"Accepted sequence {data.sequence} using "
                        f"{data.calibration_id}"
                    ),
                    related_reading_id=reading_id,
                    timestamp=received_at,
                )

                missing = bool(
                    previous
                    and data.sequence - previous["sequence"] - 1
                    >= device.missing_sequence_threshold
                )
                firmware_changed = bool(
                    previous
                    and previous["firmware_version"]
                    != data.firmware_version
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="low_voltage",
                    is_bad=data.voltage_rms < device.low_voltage_threshold,
                    severity="warning",
                    message=(
                        f"Voltage is below {device.low_voltage_threshold:.1f} V"
                    ),
                    measured=data.voltage_rms,
                    threshold=device.low_voltage_threshold,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="high_voltage",
                    is_bad=data.voltage_rms > device.high_voltage_threshold,
                    severity="critical",
                    message=(
                        f"Voltage is above {device.high_voltage_threshold:.1f} V"
                    ),
                    measured=data.voltage_rms,
                    threshold=device.high_voltage_threshold,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="high_current",
                    is_bad=data.current_rms > device.high_current_threshold,
                    severity="critical",
                    message=(
                        f"Current is above {device.high_current_threshold:.1f} A"
                    ),
                    measured=data.current_rms,
                    threshold=device.high_current_threshold,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="low_power_factor",
                    is_bad=(
                        data.power_factor
                        < device.low_power_factor_threshold
                    ),
                    severity="warning",
                    message=(
                        "Power factor is below "
                        f"{device.low_power_factor_threshold:.2f}"
                    ),
                    measured=data.power_factor,
                    threshold=device.low_power_factor_threshold,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="missing_readings",
                    is_bad=missing,
                    severity="warning",
                    message="One or more sequence numbers were not received",
                    measured=(
                        data.sequence - previous["sequence"] - 1
                        if previous
                        else 0
                    ),
                    threshold=device.missing_sequence_threshold,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="firmware_change",
                    is_bad=firmware_changed,
                    severity="warning",
                    message="Meter firmware version changed",
                    measured=None,
                    threshold=None,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="calibration_mismatch",
                    is_bad=calibration_mismatch,
                    severity="critical",
                    message=(
                        f"Reading uses non-active calibration "
                        f"{data.calibration_id}"
                    ),
                    measured=None,
                    threshold=None,
                    timestamp=data.timestamp,
                )
                self._set_warning(
                    connection,
                    device_id=data.device_id,
                    reading_id=reading_id,
                    warning_type="stale_device_data",
                    is_bad=False,
                    severity="critical",
                    message="Device data is stale",
                    measured=0,
                    threshold=device.stale_after_seconds,
                    timestamp=data.timestamp,
                )

            reading = self.get_reading(reading_id)
            assert reading is not None
            return reading

    @staticmethod
    def _register_delta(
        previous: float | None,
        current: float,
        register_max: float | None,
    ) -> tuple[float, str | None]:
        if previous is None:
            return 0.0, None
        if current >= previous:
            return current - previous, None
        if (
            register_max is not None
            and previous >= register_max * 0.9
            and current <= register_max * 0.1
        ):
            return (register_max - previous) + current, "rollover"
        return 0.0, "reset"

    def get_reading(self, reading_id: str) -> MeterReading | None:
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM meter_readings WHERE id = ?",
                (reading_id,),
            ).fetchone()
        return self._meter_reading_from_row(row) if row else None

    def list_readings(
        self,
        *,
        device_id: str | None = None,
        limit: int = 500,
    ) -> list[MeterReading]:
        with self.database.session() as connection:
            if device_id:
                rows = connection.execute(
                    """
                    SELECT * FROM meter_readings
                    WHERE device_id = ?
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (device_id, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM meter_readings
                    ORDER BY timestamp DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [self._meter_reading_from_row(row) for row in rows]

    def device_overviews(self) -> list[DeviceOverview]:
        self.check_stale_devices()
        overviews: list[DeviceOverview] = []
        with self.database.session() as connection:
            for device in self.list_devices():
                latest = connection.execute(
                    """
                    SELECT * FROM meter_readings
                    WHERE device_id = ?
                    ORDER BY sequence DESC LIMIT 1
                    """,
                    (device.device_id,),
                ).fetchone()
                counts = connection.execute(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM meter_readings
                         WHERE device_id = ?) AS reading_count,
                        (SELECT COUNT(*) FROM meter_warnings
                         WHERE device_id = ?
                         AND state IN ('active', 'acknowledged'))
                         AS warning_count
                    """,
                    (device.device_id, device.device_id),
                ).fetchone()
                overviews.append(
                    DeviceOverview(
                        device=device,
                        latest_reading=(
                            self._meter_reading_from_row(latest)
                            if latest
                            else None
                        ),
                        active_warning_count=counts["warning_count"],
                        reading_count=counts["reading_count"],
                    )
                )
        return overviews

    def dashboard_summary(self) -> MeterDashboardSummary:
        self.check_stale_devices()
        devices = self.list_devices()
        readings = self.list_readings(limit=1)
        latest = readings[0] if readings else None
        now = utc_now()
        online = sum(
            device.last_seen_at is not None
            and (now - device.last_seen_at).total_seconds()
            <= device.stale_after_seconds
            for device in devices
        )
        with self.database.session() as connection:
            latest_rows = connection.execute(
                """
                SELECT reading.*
                FROM meter_readings reading
                JOIN (
                    SELECT device_id, MAX(sequence) AS sequence
                    FROM meter_readings GROUP BY device_id
                ) latest
                ON reading.device_id = latest.device_id
                AND reading.sequence = latest.sequence
                """
            ).fetchall()
            warning_count = connection.execute(
                """
                SELECT COUNT(*) AS count FROM meter_warnings
                WHERE state IN ('active', 'acknowledged')
                """
            ).fetchone()["count"]
        return MeterDashboardSummary(
            generated_at=now,
            device_count=len(devices),
            online_device_count=online,
            latest_reading=latest,
            cumulative_import_energy_wh=sum(
                row["import_energy_wh"] for row in latest_rows
            ),
            cumulative_export_energy_wh=sum(
                row["export_energy_wh"] for row in latest_rows
            ),
            interval_energy_wh=sum(
                row["interval_import_energy_wh"] for row in latest_rows
            ),
            estimated_cost=sum(
                row["cumulative_cost"] for row in latest_rows
            ),
            active_warnings=warning_count,
            latest_calibration_id=(
                latest.calibration_id if latest else None
            ),
            latest_firmware_version=(
                latest.firmware_version if latest else None
            ),
        )

    def list_audit_log(
        self,
        *,
        device_id: str | None = None,
        event_type: str | None = None,
        limit: int = 500,
    ) -> list[AuditLogEntry]:
        clauses: list[str] = []
        parameters: list[object] = []
        if device_id:
            clauses.append("device_id = ?")
            parameters.append(device_id)
        if event_type:
            clauses.append("event_type = ?")
            parameters.append(event_type)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        parameters.append(limit)
        with self.database.session() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM audit_log
                {where}
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [AuditLogEntry(**dict(row)) for row in rows]

    def list_warnings(
        self,
        *,
        device_id: str | None = None,
        state: MeterWarningState | None = None,
        limit: int = 500,
    ) -> list[MeterWarning]:
        self.check_stale_devices()
        clauses: list[str] = []
        parameters: list[object] = []
        if device_id:
            clauses.append("device_id = ?")
            parameters.append(device_id)
        if state:
            clauses.append("state = ?")
            parameters.append(state)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        parameters.append(limit)
        with self.database.session() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM meter_warnings
                {where}
                ORDER BY triggered_at DESC
                LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [MeterWarning(**dict(row)) for row in rows]

    def acknowledge_warning(self, warning_id: str) -> MeterWarning | None:
        now = utc_now()
        with self.database.transaction() as connection:
            warning = connection.execute(
                "SELECT * FROM meter_warnings WHERE id = ?",
                (warning_id,),
            ).fetchone()
            if warning is None:
                return None
            if warning["state"] == "active":
                connection.execute(
                    """
                    UPDATE meter_warnings
                    SET state = 'acknowledged', acknowledged_at = ?
                    WHERE id = ?
                    """,
                    (to_iso(now), warning_id),
                )
                self._write_audit(
                    connection,
                    device_id=warning["device_id"],
                    event_type="warning_acknowledged",
                    severity="info",
                    message=(
                        f"Warning {warning['warning_type']} acknowledged"
                    ),
                    related_reading_id=warning["reading_id"],
                    timestamp=now,
                )
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM meter_warnings WHERE id = ?",
                (warning_id,),
            ).fetchone()
        return MeterWarning(**dict(row))

    def check_stale_devices(self) -> None:
        now = utc_now()
        with self.database.transaction() as connection:
            rows = connection.execute(
                """
                SELECT * FROM devices
                WHERE status = 'active' AND last_seen_at IS NOT NULL
                """
            ).fetchall()
            for row in rows:
                age = (now - from_iso(row["last_seen_at"])).total_seconds()
                self._set_warning(
                    connection,
                    device_id=row["device_id"],
                    reading_id=None,
                    warning_type="stale_device_data",
                    is_bad=age > row["stale_after_seconds"],
                    severity="critical",
                    message=(
                        f"No reading received for {age:.0f} seconds"
                    ),
                    measured=age,
                    threshold=row["stale_after_seconds"],
                    timestamp=now,
                )

    def create_validation_test(
        self,
        data: ValidationTestCreate,
    ) -> ValidationReport:
        if self.get_device(data.device_id) is None:
            raise LookupError("Device not found")
        calibration = self.get_calibration(data.calibration_id)
        if calibration is None or calibration.device_id != data.device_id:
            raise LookupError(
                "Calibration profile does not exist for this device"
            )

        test_id = str(uuid4())
        result_rows: list[dict[str, object]] = []
        all_errors: list[float] = []
        with self.database.session() as connection:
            for reference in data.reference_measurements:
                row = connection.execute(
                    """
                    SELECT * FROM meter_readings
                    WHERE device_id = ?
                    ORDER BY ABS(
                        julianday(timestamp) - julianday(?)
                    )
                    LIMIT 1
                    """,
                    (data.device_id, to_iso(reference.timestamp)),
                ).fetchone()
                if row is None:
                    raise ValueError(
                        "No stored meter reading is available for validation"
                    )
                distance = abs(
                    (
                        from_iso(row["timestamp"])
                        - reference.timestamp.astimezone(timezone.utc)
                    ).total_seconds()
                )
                if distance > 300:
                    raise ValueError(
                        "No meter reading is within five minutes of "
                        f"{reference.timestamp.isoformat()}"
                    )
                errors = [
                    percent_error(
                        row["voltage_rms"],
                        reference.reference_voltage_rms,
                    ),
                    percent_error(
                        row["current_rms"],
                        reference.reference_current_rms,
                    ),
                    percent_error(
                        row["active_power_w"],
                        reference.reference_active_power_w,
                    ),
                    percent_error(
                        row["import_energy_wh"],
                        reference.reference_energy_wh,
                    ),
                ]
                all_errors.extend(errors)
                point_mean = fmean(errors)
                result_rows.append(
                    {
                        "id": str(uuid4()),
                        "meter_reading_id": row["id"],
                        "timestamp": to_iso(reference.timestamp),
                        "reference_voltage_rms": (
                            reference.reference_voltage_rms
                        ),
                        "reference_current_rms": (
                            reference.reference_current_rms
                        ),
                        "reference_active_power_w": (
                            reference.reference_active_power_w
                        ),
                        "reference_energy_wh": (
                            reference.reference_energy_wh
                        ),
                        "meter_voltage_rms": row["voltage_rms"],
                        "meter_current_rms": row["current_rms"],
                        "meter_active_power_w": row["active_power_w"],
                        "meter_energy_wh": row["import_energy_wh"],
                        "voltage_error_percent": errors[0],
                        "current_error_percent": errors[1],
                        "active_power_error_percent": errors[2],
                        "energy_error_percent": errors[3],
                        "mean_error_percent": point_mean,
                        "result": (
                            "pass"
                            if max(errors)
                            <= data.accuracy_target_percent
                            else "fail"
                        ),
                    }
                )

        mean_error = fmean(all_errors)
        worst_error = max(all_errors)
        overall_result = (
            "pass"
            if worst_error <= data.accuracy_target_percent
            else "fail"
        )
        created_at = utc_now()
        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO validation_tests (
                    id, test_name, device_id, calibration_id,
                    test_date, accuracy_target_percent, sample_count,
                    mean_error_percent, worst_case_error_percent,
                    result, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    test_id,
                    data.test_name.strip(),
                    data.device_id,
                    data.calibration_id,
                    to_iso(data.test_date),
                    data.accuracy_target_percent,
                    len(result_rows),
                    mean_error,
                    worst_error,
                    overall_result,
                    to_iso(created_at),
                ),
            )
            for row in result_rows:
                connection.execute(
                    """
                    INSERT INTO validation_results (
                        id, validation_test_id, meter_reading_id,
                        timestamp, reference_voltage_rms,
                        reference_current_rms, reference_active_power_w,
                        reference_energy_wh, meter_voltage_rms,
                        meter_current_rms, meter_active_power_w,
                        meter_energy_wh, voltage_error_percent,
                        current_error_percent, active_power_error_percent,
                        energy_error_percent, mean_error_percent, result
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                    """,
                    (
                        row["id"],
                        test_id,
                        row["meter_reading_id"],
                        row["timestamp"],
                        row["reference_voltage_rms"],
                        row["reference_current_rms"],
                        row["reference_active_power_w"],
                        row["reference_energy_wh"],
                        row["meter_voltage_rms"],
                        row["meter_current_rms"],
                        row["meter_active_power_w"],
                        row["meter_energy_wh"],
                        row["voltage_error_percent"],
                        row["current_error_percent"],
                        row["active_power_error_percent"],
                        row["energy_error_percent"],
                        row["mean_error_percent"],
                        row["result"],
                    ),
                )
            self._write_audit(
                connection,
                device_id=data.device_id,
                event_type="validation_test_created",
                severity="info",
                message=(
                    f"Validation test {data.test_name} completed with "
                    f"{overall_result.upper()} result"
                ),
                timestamp=created_at,
            )
        report = self.get_validation_report(test_id)
        assert report is not None
        return report

    def list_validation_tests(self) -> list[ValidationTestSummary]:
        with self.database.session() as connection:
            rows = connection.execute(
                """
                SELECT * FROM validation_tests
                ORDER BY test_date DESC
                """
            ).fetchall()
        return [ValidationTestSummary(**dict(row)) for row in rows]

    def get_validation_report(
        self,
        test_id: str,
    ) -> ValidationReport | None:
        with self.database.session() as connection:
            test = connection.execute(
                "SELECT * FROM validation_tests WHERE id = ?",
                (test_id,),
            ).fetchone()
            if test is None:
                return None
            rows = connection.execute(
                """
                SELECT * FROM validation_results
                WHERE validation_test_id = ?
                ORDER BY timestamp
                """,
                (test_id,),
            ).fetchall()
        return ValidationReport(
            **dict(test),
            results=[ValidationResult(**dict(row)) for row in rows],
        )

    def seed_demo_data(self) -> None:
        with self.database.session() as connection:
            count = connection.execute(
                "SELECT COUNT(*) AS count FROM devices"
            ).fetchone()["count"]
        if count:
            return

        self.register_device(
            DeviceCreate(
                device_id="meter-001",
                display_name="Main Distribution Meter",
                location="Electrical Room A",
                cost_per_kwh=0.18,
                low_voltage_threshold=114,
                high_voltage_threshold=126,
                high_current_threshold=20,
                low_power_factor_threshold=0.9,
                stale_after_seconds=120,
            )
        )
        self.create_calibration(
            CalibrationProfileCreate(
                calibration_id="CAL-2026-001",
                device_id="meter-001",
                calibration_date=utc_now() - timedelta(days=12),
                voltage_gain_correction=1.0008,
                current_gain_correction=0.9994,
                phase_correction_degrees=-0.04,
                power_gain_correction=1.0003,
                temperature_compensation_notes=(
                    "Simulated 20 C to 40 C compensation verification."
                ),
                reference_instrument_notes=(
                    "Simulated traceable 0.1% reference analyzer."
                ),
                operator_notes=(
                    "Educational calibration profile for software testing."
                ),
                active_or_retired_status="active",
            )
        )

        start = utc_now() - timedelta(minutes=47 * 5)
        energy_wh = 481_000.0
        seeded: list[MeterReading] = []
        for index in range(48):
            timestamp = start + timedelta(minutes=index * 5)
            voltage = 120.1 + math.sin(index / 5) * 0.65
            current = 7.4 + math.sin(index / 3.5) * 1.45
            power_factor = 0.975 + math.sin(index / 8) * 0.009
            apparent = voltage * current
            active = apparent * power_factor
            reactive = math.sqrt(max(apparent**2 - active**2, 0))
            if index:
                energy_wh += active * (5 / 60)
            seeded.append(
                self.submit_reading(
                    MeterReadingCreate(
                        device_id="meter-001",
                        sequence=18_355 + index,
                        timestamp=timestamp,
                        voltage_rms=voltage,
                        current_rms=current,
                        active_power_w=active,
                        reactive_power_var=reactive,
                        apparent_power_va=apparent,
                        power_factor=power_factor,
                        frequency_hz=(
                            60 + math.sin(index / 6) * 0.012
                        ),
                        import_energy_wh=energy_wh,
                        export_energy_wh=0,
                        calibration_id="CAL-2026-001",
                        firmware_version="1.0.0",
                    )
                )
            )

        references = []
        for reading in seeded[-5:]:
            references.append(
                {
                    "timestamp": reading.timestamp,
                    "reference_voltage_rms": reading.voltage_rms / 1.0008,
                    "reference_current_rms": reading.current_rms / 0.9994,
                    "reference_active_power_w": reading.active_power_w / 1.0003,
                    "reference_energy_wh": reading.import_energy_wh / 1.0002,
                }
            )
        self.create_validation_test(
            ValidationTestCreate(
                test_name="Bench Verification - Nominal Load",
                device_id="meter-001",
                calibration_id="CAL-2026-001",
                test_date=utc_now(),
                accuracy_target_percent=0.5,
                reference_measurements=references,
            )
        )

    def _set_warning(
        self,
        connection: sqlite3.Connection,
        *,
        device_id: str,
        reading_id: str | None,
        warning_type: str,
        is_bad: bool,
        severity: str,
        message: str,
        measured: float | None,
        threshold: float | None,
        timestamp: datetime,
    ) -> None:
        existing = connection.execute(
            """
            SELECT * FROM meter_warnings
            WHERE device_id = ? AND warning_type = ?
            AND state IN ('active', 'acknowledged')
            ORDER BY triggered_at DESC LIMIT 1
            """,
            (device_id, warning_type),
        ).fetchone()
        if is_bad and existing is None:
            connection.execute(
                """
                INSERT INTO meter_warnings (
                    id, device_id, reading_id, warning_type, state,
                    severity, message, measured_value, threshold_value,
                    triggered_at, acknowledged_at, resolved_at
                ) VALUES (?, ?, ?, ?, 'active', ?, ?, ?, ?, ?, NULL, NULL)
                """,
                (
                    str(uuid4()),
                    device_id,
                    reading_id,
                    warning_type,
                    severity,
                    message,
                    measured,
                    threshold,
                    to_iso(timestamp),
                ),
            )
        elif not is_bad and existing is not None:
            connection.execute(
                """
                UPDATE meter_warnings
                SET state = 'resolved', resolved_at = ?
                WHERE id = ?
                """,
                (to_iso(timestamp), existing["id"]),
            )

    @staticmethod
    def _write_audit(
        connection: sqlite3.Connection,
        *,
        device_id: str | None,
        event_type: str,
        severity: str,
        message: str,
        related_reading_id: str | None = None,
        timestamp: datetime | None = None,
    ) -> None:
        connection.execute(
            """
            INSERT INTO audit_log (
                id, timestamp, device_id, event_type, severity,
                message, related_reading_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                str(uuid4()),
                to_iso(timestamp or utc_now()),
                device_id,
                event_type,
                severity,
                message,
                related_reading_id,
            ),
        )

    @staticmethod
    def _device_from_row(row: sqlite3.Row) -> Device:
        return Device(**dict(row))

    @staticmethod
    def _calibration_from_row(row: sqlite3.Row) -> CalibrationProfile:
        values = dict(row)
        values["active_or_retired_status"] = values.pop("status")
        return CalibrationProfile(**values)

    @staticmethod
    def _meter_reading_from_row(row: sqlite3.Row) -> MeterReading:
        return MeterReading(**dict(row))
