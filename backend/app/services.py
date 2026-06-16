from __future__ import annotations

import random
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import fmean
from threading import RLock
from uuid import uuid4

from .database import Database
from .models import (
    AnalyticsLeader,
    Circuit,
    CircuitCreate,
    CircuitDetail,
    CircuitUpdate,
    DashboardSummary,
    EnergyAnalytics,
    HistoryPeriod,
    HistoryPoint,
    HistoryResponse,
    MeasurementCreate,
    Reading,
    SimulationConfiguration,
    SimulationStatus,
    UserSettings,
    UserSettingsUpdate,
    WarningEvent,
    WarningState,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def to_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def from_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def calculate_electrical_values(
    *,
    voltage: float,
    current: float,
    power_factor: float,
    interval_hours: float,
    previous_energy_kwh: float,
    previous_cost: float,
    cost_per_kwh: float,
) -> dict[str, float]:
    """Calculate power, energy, and cost from measured electrical values.

    Apparent power is S = V * I.
    Real power is P = V * I * PF.
    Incremental energy is kWh = watts * elapsed hours / 1000.
    """
    apparent_power_va = voltage * current
    real_power_w = apparent_power_va * power_factor
    energy_increment_kwh = real_power_w * interval_hours / 1000
    cost_increment = energy_increment_kwh * cost_per_kwh

    return {
        "real_power_w": real_power_w,
        "apparent_power_va": apparent_power_va,
        "energy_increment_kwh": energy_increment_kwh,
        "cost_increment": cost_increment,
        "energy_kwh": previous_energy_kwh + energy_increment_kwh,
        "estimated_cost": previous_cost + cost_increment,
    }


class EnergyMonitorStore:
    def __init__(
        self,
        database_path: str,
        *,
        random_seed: int | None = None,
        seed_history: bool = True,
    ) -> None:
        self.database = Database(database_path)
        self._random = random.Random(random_seed)
        self._lock = RLock()
        self._ensure_singletons()
        self.seed(include_history=seed_history)
        self._reset_real_clock()

    def _ensure_singletons(self) -> None:
        now = utc_now()
        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO settings (
                    id,
                    default_cost_per_kwh,
                    default_current_threshold,
                    default_power_threshold_w,
                    default_power_factor_threshold,
                    warning_consecutive_readings
                ) VALUES (1, 0.18, 15, 1800, 0.85, 3)
                """
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO simulation_state (
                    id, status, mode, speed_multiplier,
                    simulated_time, last_tick_real
                ) VALUES (1, 'running', 'realtime', 1, ?, ?)
                """,
                (to_iso(now), to_iso(now)),
            )

    def _reset_real_clock(self) -> None:
        with self.database.transaction() as connection:
            connection.execute(
                "UPDATE simulation_state SET last_tick_real = ? WHERE id = 1",
                (to_iso(utc_now()),),
            )

    def seed(self, *, include_history: bool = True) -> None:
        with self.database.transaction() as connection:
            existing = connection.execute(
                "SELECT COUNT(*) AS count FROM circuits"
            ).fetchone()["count"]
        if existing:
            return

        defaults = [
            CircuitCreate(
                name="HVAC System",
                nominal_voltage=240,
                base_current=12.8,
                power_factor=0.91,
                current_threshold=18,
                power_threshold_w=4_500,
                power_factor_threshold=0.85,
                cost_per_kwh=0.18,
            ),
            CircuitCreate(
                name="Lighting Panel",
                nominal_voltage=120,
                base_current=4.6,
                power_factor=0.96,
                current_threshold=12,
                power_threshold_w=1_400,
                power_factor_threshold=0.85,
                cost_per_kwh=0.18,
            ),
            CircuitCreate(
                name="Server Rack",
                nominal_voltage=120,
                base_current=8.2,
                power_factor=0.98,
                current_threshold=15,
                power_threshold_w=1_800,
                power_factor_threshold=0.85,
                cost_per_kwh=0.18,
            ),
            CircuitCreate(
                name="Workshop Outlets",
                nominal_voltage=120,
                base_current=10.5,
                power_factor=0.82,
                current_threshold=14,
                power_threshold_w=1_500,
                power_factor_threshold=0.85,
                cost_per_kwh=0.18,
            ),
        ]
        for circuit in defaults:
            self.add_circuit(circuit, create_baseline=False)

        if include_history:
            self._seed_historical_readings()
        else:
            for circuit in self.list_circuits():
                self._generate_simulated_reading(
                    circuit=circuit,
                    timestamp=utc_now(),
                    interval_seconds=0,
                )

    def _seed_historical_readings(self) -> None:
        end_time = utc_now().replace(minute=0, second=0, microsecond=0)
        start_time = end_time - timedelta(days=30)
        timestamp = start_time
        interval_seconds = 6 * 60 * 60

        while timestamp <= end_time:
            hour = timestamp.hour
            daily_factor = 0.72 + 0.34 * (
                1 if 7 <= hour <= 21 else 0.45
            )
            for circuit in self.list_circuits():
                self._generate_simulated_reading(
                    circuit=circuit,
                    timestamp=timestamp,
                    interval_seconds=interval_seconds,
                    load_factor=daily_factor,
                )
            timestamp += timedelta(seconds=interval_seconds)

        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE simulation_state
                SET simulated_time = ?, last_tick_real = ?
                WHERE id = 1
                """,
                (to_iso(end_time), to_iso(utc_now())),
            )

    def list_circuits(self) -> list[Circuit]:
        with self.database.session() as connection:
            rows = connection.execute(
                "SELECT * FROM circuits ORDER BY created_at"
            ).fetchall()
        return [self._circuit_from_row(row) for row in rows]

    def get_circuit(self, circuit_id: str) -> Circuit | None:
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM circuits WHERE id = ?",
                (circuit_id,),
            ).fetchone()
        return self._circuit_from_row(row) if row else None

    def add_circuit(
        self,
        data: CircuitCreate,
        *,
        create_baseline: bool = True,
    ) -> Circuit:
        settings = self.get_settings()
        defaults: dict[str, float] = {}
        if "cost_per_kwh" not in data.model_fields_set:
            defaults["cost_per_kwh"] = settings.default_cost_per_kwh
        if "current_threshold" not in data.model_fields_set:
            defaults["current_threshold"] = settings.default_current_threshold
        if "power_threshold_w" not in data.model_fields_set:
            defaults["power_threshold_w"] = (
                settings.default_power_threshold_w
            )
        if "power_factor_threshold" not in data.model_fields_set:
            defaults["power_factor_threshold"] = (
                settings.default_power_factor_threshold
            )
        if defaults:
            data = data.model_copy(update=defaults)

        circuit_id = str(uuid4())
        created_at = utc_now()
        with self.database.transaction() as connection:
            connection.execute(
                """
                INSERT INTO circuits (
                    id, name, nominal_voltage, base_current, power_factor,
                    current_threshold, power_threshold_w,
                    power_factor_threshold, cost_per_kwh,
                    cumulative_energy_kwh, cumulative_cost, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    circuit_id,
                    data.name,
                    data.nominal_voltage,
                    data.base_current,
                    data.power_factor,
                    data.current_threshold,
                    data.power_threshold_w,
                    data.power_factor_threshold,
                    data.cost_per_kwh,
                    to_iso(created_at),
                ),
            )
        circuit = self.get_circuit(circuit_id)
        assert circuit is not None
        if create_baseline:
            self._generate_simulated_reading(
                circuit=circuit,
                timestamp=self.get_simulation_status().simulated_time,
                interval_seconds=0,
            )
            circuit = self.get_circuit(circuit_id)
            assert circuit is not None
        return circuit

    def update_circuit(
        self,
        circuit_id: str,
        data: CircuitUpdate,
    ) -> Circuit | None:
        updates = data.model_dump(exclude_unset=True, exclude_none=True)
        if not updates or self.get_circuit(circuit_id) is None:
            return self.get_circuit(circuit_id)

        columns = ", ".join(f"{column} = ?" for column in updates)
        values = [*updates.values(), circuit_id]
        with self.database.transaction() as connection:
            connection.execute(
                f"UPDATE circuits SET {columns} WHERE id = ?",
                values,
            )
            threshold_fields = {
                "current_threshold",
                "power_threshold_w",
                "power_factor_threshold",
            }
            if threshold_fields.intersection(updates):
                resolved_at = to_iso(
                    self.get_simulation_status().simulated_time
                )
                connection.execute(
                    """
                    UPDATE warnings
                    SET state = 'resolved', resolved_at = ?
                    WHERE circuit_id = ?
                    AND state IN ('active', 'acknowledged')
                    """,
                    (resolved_at, circuit_id),
                )
                connection.execute(
                    "DELETE FROM warning_counters WHERE circuit_id = ?",
                    (circuit_id,),
                )
        return self.get_circuit(circuit_id)

    def get_settings(self) -> UserSettings:
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM settings WHERE id = 1"
            ).fetchone()
        return UserSettings(**dict(row))

    def update_settings(
        self,
        data: UserSettingsUpdate,
    ) -> UserSettings:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE settings SET
                    default_cost_per_kwh = ?,
                    default_current_threshold = ?,
                    default_power_threshold_w = ?,
                    default_power_factor_threshold = ?,
                    warning_consecutive_readings = ?
                WHERE id = 1
                """,
                (
                    data.default_cost_per_kwh,
                    data.default_current_threshold,
                    data.default_power_threshold_w,
                    data.default_power_factor_threshold,
                    data.warning_consecutive_readings,
                ),
            )
        return self.get_settings()

    def get_simulation_status(self) -> SimulationStatus:
        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM simulation_state WHERE id = 1"
            ).fetchone()
        return SimulationStatus(
            running=row["status"] == "running",
            mode=row["mode"],
            speed_multiplier=row["speed_multiplier"],
            simulated_time=from_iso(row["simulated_time"]),
            last_tick_real=from_iso(row["last_tick_real"]),
        )

    def pause_simulation(self) -> SimulationStatus:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE simulation_state
                SET status = 'paused', last_tick_real = ?
                WHERE id = 1
                """,
                (to_iso(utc_now()),),
            )
        return self.get_simulation_status()

    def resume_simulation(self) -> SimulationStatus:
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE simulation_state
                SET status = 'running', last_tick_real = ?
                WHERE id = 1
                """,
                (to_iso(utc_now()),),
            )
        return self.get_simulation_status()

    def configure_simulation(
        self,
        configuration: SimulationConfiguration,
    ) -> SimulationStatus:
        speed = (
            1.0
            if configuration.mode == "realtime"
            else configuration.speed_multiplier
        )
        with self.database.transaction() as connection:
            connection.execute(
                """
                UPDATE simulation_state
                SET mode = ?, speed_multiplier = ?, last_tick_real = ?
                WHERE id = 1
                """,
                (
                    configuration.mode,
                    speed,
                    to_iso(utc_now()),
                ),
            )
        return self.get_simulation_status()

    def tick_simulation(self) -> list[Reading]:
        with self._lock:
            state = self.get_simulation_status()
            now = utc_now()
            if not state.running:
                return []

            real_elapsed = max(
                0.0,
                (now - state.last_tick_real).total_seconds(),
            )
            if real_elapsed < 0.75:
                return []

            simulated_elapsed = real_elapsed * state.speed_multiplier
            simulated_time = state.simulated_time + timedelta(
                seconds=simulated_elapsed
            )
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    UPDATE simulation_state
                    SET simulated_time = ?, last_tick_real = ?
                    WHERE id = 1
                    """,
                    (to_iso(simulated_time), to_iso(now)),
                )

            return [
                self._generate_simulated_reading(
                    circuit=circuit,
                    timestamp=simulated_time,
                    interval_seconds=simulated_elapsed,
                )
                for circuit in self.list_circuits()
            ]

    def simulate(
        self,
        *,
        interval_minutes: float,
        circuit_id: str | None = None,
    ) -> list[Reading] | None:
        with self._lock:
            state = self.get_simulation_status()
            interval_seconds = interval_minutes * 60
            simulated_time = state.simulated_time + timedelta(
                seconds=interval_seconds
            )
            circuits = (
                [self.get_circuit(circuit_id)]
                if circuit_id
                else self.list_circuits()
            )
            if not circuits or any(circuit is None for circuit in circuits):
                return None

            with self.database.transaction() as connection:
                connection.execute(
                    """
                    UPDATE simulation_state
                    SET simulated_time = ?, last_tick_real = ?
                    WHERE id = 1
                    """,
                    (to_iso(simulated_time), to_iso(utc_now())),
                )

            return [
                self._generate_simulated_reading(
                    circuit=circuit,
                    timestamp=simulated_time,
                    interval_seconds=interval_seconds,
                )
                for circuit in circuits
                if circuit is not None
            ]

    def reset_simulation(self) -> SimulationStatus:
        with self._lock:
            now = utc_now()
            with self.database.transaction() as connection:
                connection.execute("DELETE FROM warning_counters")
                connection.execute("DELETE FROM warnings")
                connection.execute("DELETE FROM readings")
                connection.execute(
                    """
                    UPDATE circuits
                    SET cumulative_energy_kwh = 0, cumulative_cost = 0
                    """
                )
                connection.execute(
                    """
                    UPDATE simulation_state
                    SET status = 'paused',
                        mode = 'realtime',
                        speed_multiplier = 1,
                        simulated_time = ?,
                        last_tick_real = ?
                    WHERE id = 1
                    """,
                    (to_iso(now), to_iso(now)),
                )
            for circuit in self.list_circuits():
                self._generate_simulated_reading(
                    circuit=circuit,
                    timestamp=now,
                    interval_seconds=0,
                )
            return self.get_simulation_status()

    def record_measurement(self, data: MeasurementCreate) -> Reading | None:
        circuit = self.get_circuit(data.circuit_id)
        if circuit is None:
            return None

        timestamp = data.timestamp or utc_now()
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        if data.interval_minutes is not None:
            interval_seconds = data.interval_minutes * 60
        else:
            latest = self.get_readings(
                limit=1,
                circuit_id=data.circuit_id,
            )
            interval_seconds = (
                max(
                    0.0,
                    (timestamp - latest[0].timestamp).total_seconds(),
                )
                if latest
                else 0
            )

        state = self.get_simulation_status()
        if timestamp > state.simulated_time:
            with self.database.transaction() as connection:
                connection.execute(
                    """
                    UPDATE simulation_state
                    SET simulated_time = ?
                    WHERE id = 1
                    """,
                    (to_iso(timestamp),),
                )

        return self._record_reading(
            circuit=circuit,
            timestamp=timestamp,
            interval_seconds=interval_seconds,
            voltage=data.voltage,
            current=data.current,
            power_factor=data.power_factor,
            source="sensor",
        )

    def get_readings(
        self,
        *,
        limit: int,
        circuit_id: str | None = None,
        latest_only: bool = False,
    ) -> list[Reading]:
        with self.database.session() as connection:
            parameters: list[object] = []
            where = ""
            if circuit_id:
                where = "WHERE circuit_id = ?"
                parameters.append(circuit_id)

            if latest_only:
                query = f"""
                    SELECT r.*
                    FROM readings r
                    INNER JOIN (
                        SELECT circuit_id, MAX(rowid) AS latest_rowid
                        FROM readings
                        {where}
                        GROUP BY circuit_id
                    ) latest
                    ON latest.circuit_id = r.circuit_id
                    AND latest.latest_rowid = r.rowid
                    ORDER BY r.timestamp DESC
                    LIMIT ?
                """
            else:
                query = f"""
                    SELECT * FROM readings
                    {where}
                    ORDER BY timestamp DESC
                    LIMIT ?
                """
            parameters.append(limit)
            rows = connection.execute(query, parameters).fetchall()
        return [self._reading_from_row(row) for row in rows]

    def list_warnings(
        self,
        *,
        state: WarningState | None = None,
        circuit_id: str | None = None,
        limit: int = 200,
    ) -> list[WarningEvent]:
        clauses: list[str] = []
        parameters: list[object] = []
        if state:
            clauses.append("state = ?")
            parameters.append(state)
        if circuit_id:
            clauses.append("circuit_id = ?")
            parameters.append(circuit_id)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        parameters.append(limit)

        with self.database.session() as connection:
            rows = connection.execute(
                f"""
                SELECT * FROM warnings
                {where}
                ORDER BY triggered_at DESC
                LIMIT ?
                """,
                parameters,
            ).fetchall()
        return [self._warning_from_row(row) for row in rows]

    def acknowledge_warning(self, warning_id: str) -> WarningEvent | None:
        acknowledged_at = utc_now()
        with self.database.transaction() as connection:
            warning = connection.execute(
                "SELECT * FROM warnings WHERE id = ?",
                (warning_id,),
            ).fetchone()
            if warning is None:
                return None
            if warning["state"] == "active":
                connection.execute(
                    """
                    UPDATE warnings
                    SET state = 'acknowledged', acknowledged_at = ?
                    WHERE id = ?
                    """,
                    (to_iso(acknowledged_at), warning_id),
                )
        with self.database.session() as connection:
            updated = connection.execute(
                "SELECT * FROM warnings WHERE id = ?",
                (warning_id,),
            ).fetchone()
        return self._warning_from_row(updated)

    def summary(self) -> DashboardSummary:
        latest = self.get_readings(limit=10_000, latest_only=True)
        demand = self._demand_statistics()
        warnings = self.list_warnings(limit=10_000)
        circuits = self.list_circuits()
        total_apparent = sum(item.apparent_power_va for item in latest)
        total_real = sum(item.real_power_w for item in latest)

        return DashboardSummary(
            generated_at=utc_now(),
            active_circuits=len(circuits),
            average_voltage=(
                fmean(item.voltage for item in latest) if latest else 0
            ),
            total_current=sum(item.current for item in latest),
            total_real_power_w=total_real,
            total_apparent_power_va=total_apparent,
            average_power_factor=(
                total_real / total_apparent if total_apparent else 0
            ),
            total_energy_kwh=sum(
                circuit.cumulative_energy_kwh for circuit in circuits
            ),
            total_estimated_cost=sum(
                circuit.cumulative_cost for circuit in circuits
            ),
            peak_power_demand_w=demand["peak"],
            average_power_demand_w=demand["average"],
            active_warnings=sum(item.state == "active" for item in warnings),
            acknowledged_warnings=sum(
                item.state == "acknowledged" for item in warnings
            ),
            overload_warnings=sum(
                item.state in {"active", "acknowledged"}
                and item.warning_type
                in {"current_overload", "power_overload"}
                for item in warnings
            ),
            low_power_factor_warnings=sum(
                item.state in {"active", "acknowledged"}
                and item.warning_type == "low_power_factor"
                for item in warnings
            ),
        )

    def history(
        self,
        *,
        period: HistoryPeriod,
        circuit_id: str | None = None,
    ) -> HistoryResponse:
        state = self.get_simulation_status()
        cutoff, bucket = {
            "daily": (state.simulated_time - timedelta(days=1), "hour"),
            "weekly": (state.simulated_time - timedelta(days=7), "day"),
            "monthly": (state.simulated_time - timedelta(days=30), "day"),
        }[period]

        with self.database.session() as connection:
            if circuit_id:
                rows = connection.execute(
                    """
                    SELECT * FROM readings
                    WHERE circuit_id = ? AND timestamp >= ?
                    ORDER BY timestamp
                    """,
                    (circuit_id, to_iso(cutoff)),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT * FROM readings
                    WHERE timestamp >= ?
                    ORDER BY timestamp
                    """,
                    (to_iso(cutoff),),
                ).fetchall()

        bucketed: dict[datetime, list[sqlite3.Row]] = defaultdict(list)
        for row in rows:
            timestamp = from_iso(row["timestamp"])
            key = (
                timestamp.replace(minute=0, second=0, microsecond=0)
                if bucket == "hour"
                else timestamp.replace(
                    hour=0,
                    minute=0,
                    second=0,
                    microsecond=0,
                )
            )
            bucketed[key].append(row)

        points: list[HistoryPoint] = []
        for timestamp, bucket_rows in sorted(bucketed.items()):
            power_by_sample: dict[str, float] = defaultdict(float)
            current_by_sample: dict[str, float] = defaultdict(float)
            for row in bucket_rows:
                power_by_sample[row["timestamp"]] += row["real_power_w"]
                current_by_sample[row["timestamp"]] += row["current"]

            real_total = sum(row["real_power_w"] for row in bucket_rows)
            apparent_total = sum(
                row["apparent_power_va"] for row in bucket_rows
            )
            points.append(
                HistoryPoint(
                    timestamp=timestamp,
                    label=(
                        timestamp.strftime("%I %p").lstrip("0")
                        if period == "daily"
                        else timestamp.strftime("%b %d")
                    ),
                    energy_kwh=sum(
                        row["energy_increment_kwh"] for row in bucket_rows
                    ),
                    cost=sum(row["cost_increment"] for row in bucket_rows),
                    average_power_w=(
                        fmean(power_by_sample.values())
                        if power_by_sample
                        else 0
                    ),
                    peak_power_w=max(
                        power_by_sample.values(),
                        default=0,
                    ),
                    average_power_factor=(
                        real_total / apparent_total if apparent_total else 0
                    ),
                    average_current=(
                        fmean(current_by_sample.values())
                        if current_by_sample
                        else 0
                    ),
                    average_voltage=(
                        fmean(row["voltage"] for row in bucket_rows)
                        if bucket_rows
                        else 0
                    ),
                )
            )

        return HistoryResponse(
            period=period,
            circuit_id=circuit_id,
            points=points,
        )

    def analytics(self) -> EnergyAnalytics:
        circuits = self.list_circuits()
        state = self.get_simulation_status()
        today = state.simulated_time.date()
        previous_day = today - timedelta(days=1)

        with self.database.session() as connection:
            peak_rows = connection.execute(
                """
                SELECT circuit_id, MAX(real_power_w) AS peak
                FROM readings
                GROUP BY circuit_id
                """
            ).fetchall()
            day_rows = connection.execute(
                """
                SELECT timestamp, energy_increment_kwh, cost_increment
                FROM readings
                WHERE timestamp >= ?
                """,
                (
                    to_iso(
                        datetime.combine(
                            previous_day,
                            datetime.min.time(),
                            tzinfo=timezone.utc,
                        )
                    ),
                ),
            ).fetchall()

        peaks = {row["circuit_id"]: row["peak"] for row in peak_rows}
        circuit_by_id = {circuit.id: circuit for circuit in circuits}

        def leader(
            values: dict[str, float],
            unit: str,
        ) -> AnalyticsLeader | None:
            if not values:
                return None
            circuit_id, value = max(values.items(), key=lambda item: item[1])
            circuit = circuit_by_id[circuit_id]
            return AnalyticsLeader(
                circuit_id=circuit_id,
                circuit_name=circuit.name,
                value=value,
                unit=unit,
            )

        today_energy = 0.0
        previous_energy = 0.0
        trailing_cost = 0.0
        trailing_cutoff = state.simulated_time - timedelta(days=1)
        for row in day_rows:
            timestamp = from_iso(row["timestamp"])
            if timestamp.date() == today:
                today_energy += row["energy_increment_kwh"]
            elif timestamp.date() == previous_day:
                previous_energy += row["energy_increment_kwh"]
            if timestamp >= trailing_cutoff:
                trailing_cost += row["cost_increment"]

        change = (
            ((today_energy - previous_energy) / previous_energy) * 100
            if previous_energy > 0
            else None
        )
        demand = self._demand_statistics()

        return EnergyAnalytics(
            generated_at=utc_now(),
            most_expensive_circuit=leader(
                {item.id: item.cumulative_cost for item in circuits},
                "USD",
            ),
            highest_energy_circuit=leader(
                {
                    item.id: item.cumulative_energy_kwh
                    for item in circuits
                },
                "kWh",
            ),
            highest_peak_demand_circuit=leader(peaks, "W"),
            daily_cost_estimate=trailing_cost,
            monthly_bill_projection=trailing_cost * 30,
            today_energy_kwh=today_energy,
            previous_day_energy_kwh=previous_energy,
            day_over_day_change_percent=change,
            average_power_demand_w=demand["average"],
            peak_power_demand_w=demand["peak"],
        )

    def circuit_detail(self, circuit_id: str) -> CircuitDetail | None:
        circuit = self.get_circuit(circuit_id)
        if circuit is None:
            return None

        readings = self.get_readings(limit=10_000, circuit_id=circuit_id)
        latest = readings[0] if readings else None
        powers = [reading.real_power_w for reading in readings]
        return CircuitDetail(
            circuit=circuit,
            latest_reading=latest,
            average_power_w=fmean(powers) if powers else 0,
            peak_power_w=max(powers, default=0),
            total_energy_kwh=circuit.cumulative_energy_kwh,
            total_cost=circuit.cumulative_cost,
            warnings=self.list_warnings(
                circuit_id=circuit_id,
                limit=100,
            ),
        )

    def export_rows(self) -> list[Reading]:
        return list(reversed(self.get_readings(limit=100_000)))

    def _generate_simulated_reading(
        self,
        *,
        circuit: Circuit,
        timestamp: datetime,
        interval_seconds: float,
        load_factor: float = 1.0,
    ) -> Reading:
        voltage = circuit.nominal_voltage * self._random.uniform(0.978, 1.022)
        current = max(
            0.01,
            circuit.base_current
            * load_factor
            * self._random.uniform(0.76, 1.24),
        )
        power_factor = min(
            1.0,
            max(
                0.35,
                circuit.power_factor + self._random.uniform(-0.045, 0.035),
            ),
        )

        if self._random.random() < 0.045:
            current = circuit.current_threshold * self._random.uniform(
                1.03,
                1.18,
            )
        if self._random.random() < 0.055:
            power_factor = self._random.uniform(0.68, 0.82)

        return self._record_reading(
            circuit=circuit,
            timestamp=timestamp,
            interval_seconds=interval_seconds,
            voltage=voltage,
            current=current,
            power_factor=power_factor,
            source="simulation",
        )

    def _record_reading(
        self,
        *,
        circuit: Circuit,
        timestamp: datetime,
        interval_seconds: float,
        voltage: float,
        current: float,
        power_factor: float,
        source: str,
    ) -> Reading:
        with self._lock:
            refreshed = self.get_circuit(circuit.id)
            if refreshed is None:
                raise ValueError("Circuit no longer exists")
            circuit = refreshed

            calculated = calculate_electrical_values(
                voltage=voltage,
                current=current,
                power_factor=power_factor,
                interval_hours=max(interval_seconds, 0) / 3600,
                previous_energy_kwh=circuit.cumulative_energy_kwh,
                previous_cost=circuit.cumulative_cost,
                cost_per_kwh=circuit.cost_per_kwh,
            )
            reading_id = str(uuid4())
            warning_flags = self._evaluate_warnings(
                circuit=circuit,
                reading_id=reading_id,
                timestamp=timestamp,
                current=current,
                real_power_w=calculated["real_power_w"],
                power_factor=power_factor,
            )
            received_at = utc_now()

            with self.database.transaction() as connection:
                connection.execute(
                    """
                    UPDATE circuits
                    SET cumulative_energy_kwh = ?, cumulative_cost = ?
                    WHERE id = ?
                    """,
                    (
                        calculated["energy_kwh"],
                        calculated["estimated_cost"],
                        circuit.id,
                    ),
                )
                connection.execute(
                    """
                    INSERT INTO readings (
                        id, circuit_id, load_name, timestamp, received_at,
                        voltage, current, real_power_w, apparent_power_va,
                        power_factor, interval_seconds,
                        energy_increment_kwh, cost_increment,
                        energy_kwh, estimated_cost, source,
                        overload_warning, current_warning, power_warning,
                        low_power_factor_warning
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?
                    )
                    """,
                    (
                        reading_id,
                        circuit.id,
                        circuit.name,
                        to_iso(timestamp),
                        to_iso(received_at),
                        voltage,
                        current,
                        calculated["real_power_w"],
                        calculated["apparent_power_va"],
                        power_factor,
                        interval_seconds,
                        calculated["energy_increment_kwh"],
                        calculated["cost_increment"],
                        calculated["energy_kwh"],
                        calculated["estimated_cost"],
                        source,
                        int(
                            warning_flags["current_overload"]
                            or warning_flags["power_overload"]
                        ),
                        int(warning_flags["current_overload"]),
                        int(warning_flags["power_overload"]),
                        int(warning_flags["low_power_factor"]),
                    ),
                )

        with self.database.session() as connection:
            row = connection.execute(
                "SELECT * FROM readings WHERE id = ?",
                (reading_id,),
            ).fetchone()
        assert row is not None
        return self._reading_from_row(row)

    def _evaluate_warnings(
        self,
        *,
        circuit: Circuit,
        reading_id: str,
        timestamp: datetime,
        current: float,
        real_power_w: float,
        power_factor: float,
    ) -> dict[str, bool]:
        settings = self.get_settings()
        conditions = {
            "current_overload": {
                "bad": current > circuit.current_threshold,
                "value": current,
                "threshold": circuit.current_threshold,
                "severity": "critical",
                "message": (
                    f"Current exceeded {circuit.current_threshold:.1f} A"
                ),
            },
            "power_overload": {
                "bad": real_power_w > circuit.power_threshold_w,
                "value": real_power_w,
                "threshold": circuit.power_threshold_w,
                "severity": "critical",
                "message": (
                    f"Real power exceeded {circuit.power_threshold_w:.0f} W"
                ),
            },
            "low_power_factor": {
                "bad": power_factor < circuit.power_factor_threshold,
                "value": power_factor,
                "threshold": circuit.power_factor_threshold,
                "severity": "warning",
                "message": (
                    "Power factor fell below "
                    f"{circuit.power_factor_threshold:.2f}"
                ),
            },
        }
        active: dict[str, bool] = {}

        with self.database.transaction() as connection:
            for warning_type, condition in conditions.items():
                row = connection.execute(
                    """
                    SELECT * FROM warning_counters
                    WHERE circuit_id = ? AND warning_type = ?
                    """,
                    (circuit.id, warning_type),
                ).fetchone()
                bad_count = row["bad_count"] if row else 0
                warning_id = row["warning_id"] if row else None

                if condition["bad"]:
                    bad_count += 1
                    if (
                        warning_id is None
                        and bad_count
                        >= settings.warning_consecutive_readings
                    ):
                        warning_id = str(uuid4())
                        connection.execute(
                            """
                            INSERT INTO warnings (
                                id, circuit_id, circuit_name, reading_id,
                                warning_type, state, severity, message,
                                measured_value, threshold_value,
                                triggered_at, acknowledged_at, resolved_at
                            ) VALUES (
                                ?, ?, ?, ?, ?, 'active', ?, ?, ?, ?, ?,
                                NULL, NULL
                            )
                            """,
                            (
                                warning_id,
                                circuit.id,
                                circuit.name,
                                reading_id,
                                warning_type,
                                condition["severity"],
                                condition["message"],
                                condition["value"],
                                condition["threshold"],
                                to_iso(timestamp),
                            ),
                        )
                    active[warning_type] = warning_id is not None
                else:
                    bad_count = 0
                    if warning_id is not None:
                        connection.execute(
                            """
                            UPDATE warnings
                            SET state = 'resolved', resolved_at = ?
                            WHERE id = ?
                            AND state IN ('active', 'acknowledged')
                            """,
                            (to_iso(timestamp), warning_id),
                        )
                    warning_id = None
                    active[warning_type] = False

                connection.execute(
                    """
                    INSERT INTO warning_counters (
                        circuit_id, warning_type, bad_count, warning_id
                    ) VALUES (?, ?, ?, ?)
                    ON CONFLICT(circuit_id, warning_type)
                    DO UPDATE SET
                        bad_count = excluded.bad_count,
                        warning_id = excluded.warning_id
                    """,
                    (
                        circuit.id,
                        warning_type,
                        bad_count,
                        warning_id,
                    ),
                )
        return active

    def _demand_statistics(self) -> dict[str, float]:
        with self.database.session() as connection:
            rows = connection.execute(
                """
                SELECT timestamp, SUM(real_power_w) AS demand
                FROM readings
                GROUP BY timestamp
                ORDER BY timestamp
                """
            ).fetchall()
        values = [row["demand"] for row in rows]
        return {
            "average": fmean(values) if values else 0,
            "peak": max(values, default=0),
        }

    @staticmethod
    def _circuit_from_row(row: sqlite3.Row) -> Circuit:
        return Circuit(**dict(row))

    @staticmethod
    def _reading_from_row(row: sqlite3.Row) -> Reading:
        return Reading(**dict(row))

    @staticmethod
    def _warning_from_row(row: sqlite3.Row) -> WarningEvent:
        return WarningEvent(**dict(row))
