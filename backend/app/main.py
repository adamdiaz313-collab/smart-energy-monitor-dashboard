import csv
import io
import os
from datetime import datetime
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .metrology import (
    DuplicateSequenceError,
    MetrologyStore,
    OutOfOrderSequenceError,
)
from .models import (
    AuditLogEntry,
    CalibrationProfile,
    CalibrationProfileCreate,
    CalibrationProfileUpdate,
    Circuit,
    CircuitCreate,
    CircuitDetail,
    CircuitUpdate,
    DashboardSummary,
    Device,
    DeviceCreate,
    DeviceOverview,
    DeviceUpdate,
    EnergyAnalytics,
    HistoryPeriod,
    HistoryResponse,
    MeasurementCreate,
    MeterDashboardSummary,
    MeterReading,
    MeterReadingCreate,
    MeterWarning,
    MeterWarningState,
    Reading,
    ReferenceMeasurement,
    SimulationConfiguration,
    SimulationRequest,
    SimulationStatus,
    UserSettings,
    UserSettingsUpdate,
    ValidationReport,
    ValidationTestCreate,
    ValidationTestSummary,
    WarningEvent,
    WarningState,
)
from .services import EnergyMonitorStore


DEFAULT_DATABASE = (
    Path(__file__).resolve().parents[1] / "data" / "energy_monitor.db"
)
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(
    database_path: str | None = None,
    *,
    seed_history: bool = True,
) -> FastAPI:
    app = FastAPI(
        title="Smart Energy Monitor API",
        description=(
            "Persistent calibrated metrology results, validation, audit, "
            "warning, and electrical simulation API."
        ),
        version="3.0.0",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    store = EnergyMonitorStore(
        database_path or str(DEFAULT_DATABASE),
        seed_history=seed_history,
    )
    metrology = MetrologyStore(
        database_path or str(DEFAULT_DATABASE),
        seed_demo=seed_history,
    )
    app.state.store = store
    app.state.metrology = metrology

    @app.get("/api/health")
    def health_check() -> dict[str, str]:
        return {
            "status": "ok",
            "storage": "sqlite",
            "version": "3.0.0",
        }

    @app.get("/api/devices", response_model=list[Device])
    def list_devices() -> list[Device]:
        return metrology.list_devices()

    @app.get("/api/devices/overview", response_model=list[DeviceOverview])
    def device_overviews() -> list[DeviceOverview]:
        return metrology.device_overviews()

    @app.get("/api/devices/{device_id}", response_model=Device)
    def get_device(device_id: str) -> Device:
        device = metrology.get_device(device_id)
        if device is None:
            raise HTTPException(status_code=404, detail="Device not found")
        return device

    @app.get(
        "/api/devices/{device_id}/overview",
        response_model=DeviceOverview,
    )
    def get_device_overview(device_id: str) -> DeviceOverview:
        overview = next(
            (
                item
                for item in metrology.device_overviews()
                if item.device.device_id == device_id
            ),
            None,
        )
        if overview is None:
            raise HTTPException(status_code=404, detail="Device not found")
        return overview

    @app.post(
        "/api/devices",
        response_model=Device,
        status_code=status.HTTP_201_CREATED,
    )
    def register_device(device: DeviceCreate) -> Device:
        try:
            return metrology.register_device(device)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.put("/api/devices/{device_id}", response_model=Device)
    def update_device(
        device_id: str,
        device: DeviceUpdate,
    ) -> Device:
        try:
            updated = metrology.update_device(device_id, device)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error
        if updated is None:
            raise HTTPException(status_code=404, detail="Device not found")
        return updated

    @app.get(
        "/api/calibration-profiles",
        response_model=list[CalibrationProfile],
    )
    def list_calibration_profiles(
        device_id: str | None = None,
    ) -> list[CalibrationProfile]:
        return metrology.list_calibrations(device_id)

    @app.get(
        "/api/calibration-profiles/{calibration_id}",
        response_model=CalibrationProfile,
    )
    def get_calibration_profile(
        calibration_id: str,
    ) -> CalibrationProfile:
        profile = metrology.get_calibration(calibration_id)
        if profile is None:
            raise HTTPException(
                status_code=404,
                detail="Calibration profile not found",
            )
        return profile

    @app.post(
        "/api/calibration-profiles",
        response_model=CalibrationProfile,
        status_code=status.HTTP_201_CREATED,
    )
    def create_calibration_profile(
        profile: CalibrationProfileCreate,
    ) -> CalibrationProfile:
        try:
            return metrology.create_calibration(profile)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error

    @app.put(
        "/api/calibration-profiles/{calibration_id}",
        response_model=CalibrationProfile,
    )
    def update_calibration_profile(
        calibration_id: str,
        profile: CalibrationProfileUpdate,
    ) -> CalibrationProfile:
        updated = metrology.update_calibration(calibration_id, profile)
        if updated is None:
            raise HTTPException(
                status_code=404,
                detail="Calibration profile not found",
            )
        return updated

    @app.delete("/api/calibration-profiles/{calibration_id}")
    def delete_calibration_profile(
        calibration_id: str,
    ) -> dict[str, str]:
        try:
            deleted = metrology.delete_calibration(calibration_id)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Calibration profile not found",
            )
        return {"status": "deleted"}

    @app.post(
        "/api/meter-readings",
        response_model=MeterReading,
        status_code=status.HTTP_201_CREATED,
    )
    def submit_meter_reading(
        reading: MeterReadingCreate,
    ) -> MeterReading:
        try:
            return metrology.submit_reading(reading)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except (DuplicateSequenceError, OutOfOrderSequenceError) as error:
            raise HTTPException(status_code=409, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.get("/api/meter-readings", response_model=list[MeterReading])
    def list_meter_readings(
        device_id: str | None = None,
        limit: int = Query(default=500, ge=1, le=100_000),
    ) -> list[MeterReading]:
        return metrology.list_readings(device_id=device_id, limit=limit)

    @app.get(
        "/api/metrology-summary",
        response_model=MeterDashboardSummary,
    )
    def metrology_summary() -> MeterDashboardSummary:
        return metrology.dashboard_summary()

    @app.get("/api/audit-log", response_model=list[AuditLogEntry])
    def audit_log(
        device_id: str | None = None,
        event_type: str | None = None,
        limit: int = Query(default=500, ge=1, le=10_000),
    ) -> list[AuditLogEntry]:
        return metrology.list_audit_log(
            device_id=device_id,
            event_type=event_type,
            limit=limit,
        )

    @app.get("/api/meter-warnings", response_model=list[MeterWarning])
    def list_meter_warnings(
        device_id: str | None = None,
        warning_state: MeterWarningState | None = Query(
            default=None,
            alias="state",
        ),
        limit: int = Query(default=500, ge=1, le=10_000),
    ) -> list[MeterWarning]:
        return metrology.list_warnings(
            device_id=device_id,
            state=warning_state,
            limit=limit,
        )

    @app.post(
        "/api/meter-warnings/{warning_id}/acknowledge",
        response_model=MeterWarning,
    )
    def acknowledge_meter_warning(warning_id: str) -> MeterWarning:
        warning = metrology.acknowledge_warning(warning_id)
        if warning is None:
            raise HTTPException(status_code=404, detail="Warning not found")
        return warning

    @app.get(
        "/api/validation-tests",
        response_model=list[ValidationTestSummary],
    )
    def list_validation_tests() -> list[ValidationTestSummary]:
        return metrology.list_validation_tests()

    @app.get(
        "/api/validation-tests/{test_id}",
        response_model=ValidationReport,
    )
    def get_validation_report(test_id: str) -> ValidationReport:
        report = metrology.get_validation_report(test_id)
        if report is None:
            raise HTTPException(
                status_code=404,
                detail="Validation test not found",
            )
        return report

    @app.post(
        "/api/validation-tests",
        response_model=ValidationReport,
        status_code=status.HTTP_201_CREATED,
    )
    def create_validation_test(
        test: ValidationTestCreate,
    ) -> ValidationReport:
        try:
            return metrology.create_validation_test(test)
        except LookupError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    @app.post(
        "/api/validation-tests/csv",
        response_model=ValidationReport,
        status_code=status.HTTP_201_CREATED,
    )
    def create_validation_test_from_csv(
        test_name: str,
        device_id: str,
        calibration_id: str,
        test_date: datetime,
        accuracy_target_percent: float = Query(gt=0, le=20),
        payload: str = Body(media_type="text/csv"),
    ) -> ValidationReport:
        try:
            rows = csv.DictReader(io.StringIO(payload))
            references = [
                ReferenceMeasurement(
                    timestamp=row["timestamp"],
                    reference_voltage_rms=row["reference_voltage_rms"],
                    reference_current_rms=row["reference_current_rms"],
                    reference_active_power_w=(
                        row["reference_active_power_w"]
                    ),
                    reference_energy_wh=row["reference_energy_wh"],
                )
                for row in rows
            ]
            return metrology.create_validation_test(
                ValidationTestCreate(
                    test_name=test_name,
                    device_id=device_id,
                    calibration_id=calibration_id,
                    test_date=test_date,
                    accuracy_target_percent=accuracy_target_percent,
                    reference_measurements=references,
                )
            )
        except (KeyError, TypeError, ValueError) as error:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid validation CSV: {error}",
            ) from error

    @app.get("/api/circuits", response_model=list[Circuit])
    def list_circuits() -> list[Circuit]:
        return store.list_circuits()

    @app.get(
        "/api/circuits/{circuit_id}/detail",
        response_model=CircuitDetail,
    )
    def circuit_detail(circuit_id: str) -> CircuitDetail:
        detail = store.circuit_detail(circuit_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Circuit not found")
        return detail

    @app.post(
        "/api/circuits",
        response_model=Circuit,
        status_code=status.HTTP_201_CREATED,
    )
    def add_circuit(circuit: CircuitCreate) -> Circuit:
        return store.add_circuit(circuit)

    @app.put("/api/circuits/{circuit_id}", response_model=Circuit)
    def update_circuit(
        circuit_id: str,
        circuit: CircuitUpdate,
    ) -> Circuit:
        updated = store.update_circuit(circuit_id, circuit)
        if updated is None:
            raise HTTPException(status_code=404, detail="Circuit not found")
        return updated

    @app.get("/api/settings", response_model=UserSettings)
    def get_settings() -> UserSettings:
        return store.get_settings()

    @app.put("/api/settings", response_model=UserSettings)
    def update_settings(
        settings: UserSettingsUpdate,
    ) -> UserSettings:
        return store.update_settings(settings)

    @app.get(
        "/api/simulation/status",
        response_model=SimulationStatus,
    )
    def simulation_status() -> SimulationStatus:
        return store.get_simulation_status()

    @app.post(
        "/api/simulation/pause",
        response_model=SimulationStatus,
    )
    def pause_simulation() -> SimulationStatus:
        return store.pause_simulation()

    @app.post(
        "/api/simulation/resume",
        response_model=SimulationStatus,
    )
    def resume_simulation() -> SimulationStatus:
        return store.resume_simulation()

    @app.post(
        "/api/simulation/reset",
        response_model=SimulationStatus,
    )
    def reset_simulation() -> SimulationStatus:
        return store.reset_simulation()

    @app.put(
        "/api/simulation/configure",
        response_model=SimulationStatus,
    )
    def configure_simulation(
        configuration: SimulationConfiguration,
    ) -> SimulationStatus:
        return store.configure_simulation(configuration)

    @app.post(
        "/api/simulation/tick",
        response_model=list[Reading],
    )
    def tick_simulation() -> list[Reading]:
        return store.tick_simulation()

    @app.post("/api/simulate", response_model=list[Reading])
    def generate_simulated_data(
        request: SimulationRequest,
    ) -> list[Reading]:
        readings = store.simulate(
            interval_minutes=request.interval_minutes,
            circuit_id=request.circuit_id,
        )
        if readings is None:
            raise HTTPException(status_code=404, detail="Circuit not found")
        return readings

    @app.get("/api/readings", response_model=list[Reading])
    def list_readings(
        limit: int = Query(default=300, ge=1, le=100_000),
        circuit_id: str | None = None,
        latest_only: bool = False,
    ) -> list[Reading]:
        return store.get_readings(
            limit=limit,
            circuit_id=circuit_id,
            latest_only=latest_only,
        )

    @app.post(
        "/api/readings",
        response_model=Reading,
        status_code=status.HTTP_201_CREATED,
    )
    def record_measurement(
        measurement: MeasurementCreate,
    ) -> Reading:
        reading = store.record_measurement(measurement)
        if reading is None:
            raise HTTPException(status_code=404, detail="Circuit not found")
        return reading

    @app.get("/api/summary", response_model=DashboardSummary)
    def dashboard_summary() -> DashboardSummary:
        return store.summary()

    @app.get("/api/analytics", response_model=EnergyAnalytics)
    def energy_analytics() -> EnergyAnalytics:
        return store.analytics()

    @app.get("/api/history", response_model=HistoryResponse)
    def history(
        period: HistoryPeriod = "daily",
        circuit_id: str | None = None,
    ) -> HistoryResponse:
        if circuit_id and store.get_circuit(circuit_id) is None:
            raise HTTPException(status_code=404, detail="Circuit not found")
        return store.history(period=period, circuit_id=circuit_id)

    @app.get("/api/warnings", response_model=list[WarningEvent])
    def list_warnings(
        warning_state: WarningState | None = Query(
            default=None,
            alias="state",
        ),
        circuit_id: str | None = None,
        limit: int = Query(default=200, ge=1, le=10_000),
    ) -> list[WarningEvent]:
        return store.list_warnings(
            state=warning_state,
            circuit_id=circuit_id,
            limit=limit,
        )

    @app.post(
        "/api/warnings/{warning_id}/acknowledge",
        response_model=WarningEvent,
    )
    def acknowledge_warning(warning_id: str) -> WarningEvent:
        warning = store.acknowledge_warning(warning_id)
        if warning is None:
            raise HTTPException(status_code=404, detail="Warning not found")
        return warning

    @app.get("/api/readings/export")
    def export_readings() -> StreamingResponse:
        output = io.StringIO()
        fieldnames = [
            "timestamp",
            "received_at",
            "load_name",
            "source",
            "voltage",
            "current",
            "real_power_w",
            "apparent_power_va",
            "power_factor",
            "energy_increment_kwh",
            "energy_kwh",
            "cost_increment",
            "estimated_cost",
            "current_warning",
            "power_warning",
            "low_power_factor_warning",
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        for reading in store.export_rows():
            writer.writerow(
                {field: getattr(reading, field) for field in fieldnames}
            )

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={
                "Content-Disposition": (
                    'attachment; filename="smart-energy-readings.csv"'
                )
            },
        )

    if FRONTEND_DIST.exists():
        assets_path = FRONTEND_DIST / "assets"
        if assets_path.exists():
            app.mount(
                "/assets",
                StaticFiles(directory=str(assets_path)),
                name="frontend-assets",
            )

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_frontend(full_path: str) -> FileResponse:
            requested_path = FRONTEND_DIST / full_path
            if requested_path.is_file():
                return FileResponse(requested_path)
            return FileResponse(FRONTEND_DIST / "index.html")

    return app


app = create_app(
    os.getenv("ENERGY_MONITOR_DB"),
    seed_history=os.getenv("ENERGY_MONITOR_SEED_HISTORY", "1") != "0",
)
