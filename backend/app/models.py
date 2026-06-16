from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


WarningState = Literal["active", "acknowledged", "resolved"]
WarningType = Literal[
    "current_overload",
    "power_overload",
    "low_power_factor",
]
HistoryPeriod = Literal["daily", "weekly", "monthly"]
SimulationMode = Literal["realtime", "fast"]


class CircuitBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    nominal_voltage: float = Field(default=120.0, gt=0, le=600)
    base_current: float = Field(default=5.0, ge=0, le=500)
    power_factor: float = Field(default=0.95, ge=0.1, le=1.0)
    current_threshold: float = Field(default=15.0, gt=0, le=500)
    power_threshold_w: float = Field(default=1_800.0, gt=0, le=500_000)
    power_factor_threshold: float = Field(default=0.85, ge=0.1, le=1.0)
    cost_per_kwh: float = Field(default=0.18, ge=0, le=10)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        return value.strip()


class CircuitCreate(CircuitBase):
    pass


class CircuitUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    nominal_voltage: float | None = Field(default=None, gt=0, le=600)
    base_current: float | None = Field(default=None, ge=0, le=500)
    power_factor: float | None = Field(default=None, ge=0.1, le=1.0)
    current_threshold: float | None = Field(default=None, gt=0, le=500)
    power_threshold_w: float | None = Field(
        default=None, gt=0, le=500_000
    )
    power_factor_threshold: float | None = Field(
        default=None, ge=0.1, le=1.0
    )
    cost_per_kwh: float | None = Field(default=None, ge=0, le=10)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class Circuit(CircuitBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    cumulative_energy_kwh: float
    cumulative_cost: float
    created_at: datetime


class SimulationRequest(BaseModel):
    interval_minutes: float = Field(default=5.0, gt=0, le=1440)
    circuit_id: str | None = None


class SimulationConfiguration(BaseModel):
    mode: SimulationMode
    speed_multiplier: float = Field(default=1.0, ge=1, le=3600)


class SimulationStatus(BaseModel):
    running: bool
    mode: SimulationMode
    speed_multiplier: float
    simulated_time: datetime
    last_tick_real: datetime


class MeasurementCreate(BaseModel):
    circuit_id: str
    timestamp: datetime | None = None
    voltage: float = Field(gt=0, le=600)
    current: float = Field(ge=0, le=500)
    power_factor: float = Field(ge=0.1, le=1.0)
    interval_minutes: float | None = Field(default=None, gt=0, le=1440)


class Reading(BaseModel):
    id: str
    circuit_id: str
    load_name: str
    timestamp: datetime
    received_at: datetime
    voltage: float
    current: float
    real_power_w: float
    apparent_power_va: float
    power_factor: float
    energy_increment_kwh: float
    cost_increment: float
    energy_kwh: float
    estimated_cost: float
    source: Literal["simulation", "sensor"]
    overload_warning: bool
    current_warning: bool
    power_warning: bool
    low_power_factor_warning: bool


class WarningEvent(BaseModel):
    id: str
    circuit_id: str
    circuit_name: str
    reading_id: str | None
    warning_type: WarningType
    state: WarningState
    severity: Literal["warning", "critical"]
    message: str
    measured_value: float
    threshold_value: float
    triggered_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None


class UserSettings(BaseModel):
    default_cost_per_kwh: float = Field(ge=0, le=10)
    default_current_threshold: float = Field(gt=0, le=500)
    default_power_threshold_w: float = Field(gt=0, le=500_000)
    default_power_factor_threshold: float = Field(ge=0.1, le=1.0)
    warning_consecutive_readings: int = Field(ge=1, le=20)


class UserSettingsUpdate(BaseModel):
    default_cost_per_kwh: float = Field(ge=0, le=10)
    default_current_threshold: float = Field(gt=0, le=500)
    default_power_threshold_w: float = Field(gt=0, le=500_000)
    default_power_factor_threshold: float = Field(ge=0.1, le=1.0)
    warning_consecutive_readings: int = Field(ge=1, le=20)


class DashboardSummary(BaseModel):
    generated_at: datetime
    active_circuits: int
    average_voltage: float
    total_current: float
    total_real_power_w: float
    total_apparent_power_va: float
    average_power_factor: float
    total_energy_kwh: float
    total_estimated_cost: float
    peak_power_demand_w: float
    average_power_demand_w: float
    active_warnings: int
    acknowledged_warnings: int
    overload_warnings: int
    low_power_factor_warnings: int


class HistoryPoint(BaseModel):
    timestamp: datetime
    label: str
    energy_kwh: float
    cost: float
    average_power_w: float
    peak_power_w: float
    average_power_factor: float
    average_current: float
    average_voltage: float


class HistoryResponse(BaseModel):
    period: HistoryPeriod
    circuit_id: str | None
    points: list[HistoryPoint]


class AnalyticsLeader(BaseModel):
    circuit_id: str
    circuit_name: str
    value: float
    unit: str


class EnergyAnalytics(BaseModel):
    generated_at: datetime
    most_expensive_circuit: AnalyticsLeader | None
    highest_energy_circuit: AnalyticsLeader | None
    highest_peak_demand_circuit: AnalyticsLeader | None
    daily_cost_estimate: float
    monthly_bill_projection: float
    today_energy_kwh: float
    previous_day_energy_kwh: float
    day_over_day_change_percent: float | None
    average_power_demand_w: float
    peak_power_demand_w: float


class CircuitDetail(BaseModel):
    circuit: Circuit
    latest_reading: Reading | None
    average_power_w: float
    peak_power_w: float
    total_energy_kwh: float
    total_cost: float
    warnings: list[WarningEvent]


AuditSeverity = Literal["info", "warning", "critical"]
MeterWarningState = Literal["active", "acknowledged", "resolved"]
CalibrationStatus = Literal["active", "retired"]
ValidationResultState = Literal["pass", "fail"]


class DeviceCreate(BaseModel):
    device_id: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
    )
    display_name: str = Field(min_length=1, max_length=100)
    location: str = Field(default="", max_length=160)
    register_max_wh: float | None = Field(default=None, gt=0)
    cost_per_kwh: float = Field(default=0.18, ge=0, le=10)
    low_voltage_threshold: float = Field(default=108, gt=0, le=1000)
    high_voltage_threshold: float = Field(default=132, gt=0, le=1000)
    high_current_threshold: float = Field(default=15, gt=0, le=5000)
    low_power_factor_threshold: float = Field(default=0.85, ge=0, le=1)
    missing_sequence_threshold: int = Field(default=1, ge=1, le=1000)
    stale_after_seconds: int = Field(default=120, ge=5, le=86400)

    @field_validator("display_name", "location")
    @classmethod
    def clean_device_text(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_voltage_window(self) -> "DeviceCreate":
        if self.low_voltage_threshold >= self.high_voltage_threshold:
            raise ValueError(
                "low_voltage_threshold must be below high_voltage_threshold"
            )
        return self


class DeviceUpdate(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    location: str | None = Field(default=None, max_length=160)
    status: Literal["active", "inactive"] | None = None
    register_max_wh: float | None = Field(default=None, gt=0)
    cost_per_kwh: float | None = Field(default=None, ge=0, le=10)
    low_voltage_threshold: float | None = Field(
        default=None, gt=0, le=1000
    )
    high_voltage_threshold: float | None = Field(
        default=None, gt=0, le=1000
    )
    high_current_threshold: float | None = Field(
        default=None, gt=0, le=5000
    )
    low_power_factor_threshold: float | None = Field(
        default=None, ge=0, le=1
    )
    missing_sequence_threshold: int | None = Field(
        default=None, ge=1, le=1000
    )
    stale_after_seconds: int | None = Field(
        default=None, ge=5, le=86400
    )

    @field_validator("display_name", "location")
    @classmethod
    def clean_optional_device_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


class Device(DeviceCreate):
    status: Literal["active", "inactive"]
    registered_at: datetime
    last_seen_at: datetime | None
    latest_sequence: int | None
    latest_import_energy_wh: float | None
    latest_export_energy_wh: float | None
    latest_firmware_version: str | None
    latest_calibration_id: str | None


class CalibrationProfileBase(BaseModel):
    calibration_id: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
    )
    device_id: str = Field(min_length=3, max_length=64)
    calibration_date: datetime
    voltage_gain_correction: float = Field(gt=0, ge=0.8, le=1.2)
    current_gain_correction: float = Field(gt=0, ge=0.8, le=1.2)
    phase_correction_degrees: float = Field(ge=-20, le=20)
    power_gain_correction: float = Field(gt=0, ge=0.8, le=1.2)
    temperature_compensation_notes: str = Field(default="", max_length=2000)
    reference_instrument_notes: str = Field(default="", max_length=2000)
    operator_notes: str = Field(default="", max_length=2000)
    active_or_retired_status: CalibrationStatus = "active"


class CalibrationProfileCreate(CalibrationProfileBase):
    pass


class CalibrationProfileUpdate(BaseModel):
    calibration_date: datetime | None = None
    voltage_gain_correction: float | None = Field(
        default=None, ge=0.8, le=1.2
    )
    current_gain_correction: float | None = Field(
        default=None, ge=0.8, le=1.2
    )
    phase_correction_degrees: float | None = Field(
        default=None, ge=-20, le=20
    )
    power_gain_correction: float | None = Field(
        default=None, ge=0.8, le=1.2
    )
    temperature_compensation_notes: str | None = Field(
        default=None, max_length=2000
    )
    reference_instrument_notes: str | None = Field(
        default=None, max_length=2000
    )
    operator_notes: str | None = Field(default=None, max_length=2000)
    active_or_retired_status: CalibrationStatus | None = None


class CalibrationProfile(CalibrationProfileBase):
    created_at: datetime
    updated_at: datetime


class MeterReadingCreate(BaseModel):
    device_id: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]*$",
    )
    sequence: int = Field(ge=0, le=9_223_372_036_854_775_807)
    timestamp: datetime
    voltage_rms: float = Field(gt=0, le=1000)
    current_rms: float = Field(ge=0, le=5000)
    active_power_w: float = Field(ge=-5_000_000, le=5_000_000)
    reactive_power_var: float = Field(ge=-5_000_000, le=5_000_000)
    apparent_power_va: float = Field(ge=0, le=5_000_000)
    power_factor: float = Field(ge=0, le=1)
    frequency_hz: float = Field(ge=40, le=70)
    import_energy_wh: float = Field(ge=0, le=1_000_000_000_000)
    export_energy_wh: float = Field(ge=0, le=1_000_000_000_000)
    calibration_id: str = Field(min_length=3, max_length=80)
    firmware_version: str = Field(
        min_length=1,
        max_length=40,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9.+_-]*$",
    )

    @field_validator("timestamp")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value

    @model_validator(mode="after")
    def validate_power_relationships(self) -> "MeterReadingCreate":
        expected_apparent = self.voltage_rms * self.current_rms
        apparent_tolerance = max(5.0, expected_apparent * 0.05)
        if abs(self.apparent_power_va - expected_apparent) > apparent_tolerance:
            raise ValueError(
                "apparent_power_va is inconsistent with RMS voltage "
                "and current"
            )

        expected_active = self.apparent_power_va * self.power_factor
        active_tolerance = max(5.0, self.apparent_power_va * 0.08)
        if abs(abs(self.active_power_w) - expected_active) > active_tolerance:
            raise ValueError(
                "active_power_w is inconsistent with apparent power "
                "and power factor"
            )

        vector_va = (
            self.active_power_w**2 + self.reactive_power_var**2
        ) ** 0.5
        vector_tolerance = max(10.0, self.apparent_power_va * 0.15)
        if abs(vector_va - self.apparent_power_va) > vector_tolerance:
            raise ValueError(
                "apparent_power_va is inconsistent with active and "
                "reactive power"
            )
        return self


class MeterReading(MeterReadingCreate):
    id: str
    received_at: datetime
    interval_import_energy_wh: float
    interval_export_energy_wh: float
    interval_cost: float
    cumulative_cost: float


class AuditLogEntry(BaseModel):
    id: str
    timestamp: datetime
    device_id: str | None
    event_type: str
    severity: AuditSeverity
    message: str
    related_reading_id: str | None


class MeterWarning(BaseModel):
    id: str
    device_id: str
    reading_id: str | None
    warning_type: str
    state: MeterWarningState
    severity: AuditSeverity
    message: str
    measured_value: float | None
    threshold_value: float | None
    triggered_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None


class DeviceOverview(BaseModel):
    device: Device
    latest_reading: MeterReading | None
    active_warning_count: int
    reading_count: int


class MeterDashboardSummary(BaseModel):
    generated_at: datetime
    device_count: int
    online_device_count: int
    latest_reading: MeterReading | None
    cumulative_import_energy_wh: float
    cumulative_export_energy_wh: float
    interval_energy_wh: float
    estimated_cost: float
    active_warnings: int
    latest_calibration_id: str | None
    latest_firmware_version: str | None


class ReferenceMeasurement(BaseModel):
    timestamp: datetime
    reference_voltage_rms: float = Field(gt=0, le=1000)
    reference_current_rms: float = Field(ge=0, le=5000)
    reference_active_power_w: float = Field(
        ge=-5_000_000, le=5_000_000
    )
    reference_energy_wh: float = Field(ge=0, le=1_000_000_000_000)

    @field_validator("timestamp")
    @classmethod
    def require_reference_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must include a timezone")
        return value


class ValidationTestCreate(BaseModel):
    test_name: str = Field(min_length=1, max_length=160)
    device_id: str = Field(min_length=3, max_length=64)
    calibration_id: str = Field(min_length=3, max_length=80)
    test_date: datetime
    accuracy_target_percent: float = Field(gt=0, le=20)
    reference_measurements: list[ReferenceMeasurement] = Field(
        min_length=1,
        max_length=10_000,
    )


class ValidationResult(BaseModel):
    id: str
    validation_test_id: str
    meter_reading_id: str
    timestamp: datetime
    reference_voltage_rms: float
    reference_current_rms: float
    reference_active_power_w: float
    reference_energy_wh: float
    meter_voltage_rms: float
    meter_current_rms: float
    meter_active_power_w: float
    meter_energy_wh: float
    voltage_error_percent: float
    current_error_percent: float
    active_power_error_percent: float
    energy_error_percent: float
    mean_error_percent: float
    result: ValidationResultState


class ValidationTestSummary(BaseModel):
    id: str
    test_name: str
    device_id: str
    calibration_id: str
    test_date: datetime
    accuracy_target_percent: float
    sample_count: int
    mean_error_percent: float
    worst_case_error_percent: float
    result: Literal["pending", "pass", "fail"]
    created_at: datetime


class ValidationReport(ValidationTestSummary):
    results: list[ValidationResult]
