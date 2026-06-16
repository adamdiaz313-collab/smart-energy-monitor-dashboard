export type WarningState = 'active' | 'acknowledged' | 'resolved'
export type WarningType =
  | 'current_overload'
  | 'power_overload'
  | 'low_power_factor'
export type HistoryPeriod = 'daily' | 'weekly' | 'monthly'
export type SimulationMode = 'realtime' | 'fast'

export interface Circuit {
  id: string
  name: string
  nominal_voltage: number
  base_current: number
  power_factor: number
  current_threshold: number
  power_threshold_w: number
  power_factor_threshold: number
  cost_per_kwh: number
  cumulative_energy_kwh: number
  cumulative_cost: number
  created_at: string
}

export type CircuitInput = Omit<
  Circuit,
  'id' | 'created_at' | 'cumulative_energy_kwh' | 'cumulative_cost'
>

export interface Reading {
  id: string
  circuit_id: string
  load_name: string
  timestamp: string
  received_at: string
  voltage: number
  current: number
  real_power_w: number
  apparent_power_va: number
  power_factor: number
  energy_increment_kwh: number
  cost_increment: number
  energy_kwh: number
  estimated_cost: number
  source: 'simulation' | 'sensor'
  overload_warning: boolean
  current_warning: boolean
  power_warning: boolean
  low_power_factor_warning: boolean
}

export interface WarningEvent {
  id: string
  circuit_id: string
  circuit_name: string
  reading_id: string | null
  warning_type: WarningType
  state: WarningState
  severity: 'warning' | 'critical'
  message: string
  measured_value: number
  threshold_value: number
  triggered_at: string
  acknowledged_at: string | null
  resolved_at: string | null
}

export interface UserSettings {
  default_cost_per_kwh: number
  default_current_threshold: number
  default_power_threshold_w: number
  default_power_factor_threshold: number
  warning_consecutive_readings: number
}

export interface SimulationStatus {
  running: boolean
  mode: SimulationMode
  speed_multiplier: number
  simulated_time: string
  last_tick_real: string
}

export interface DashboardSummary {
  generated_at: string
  active_circuits: number
  average_voltage: number
  total_current: number
  total_real_power_w: number
  total_apparent_power_va: number
  average_power_factor: number
  total_energy_kwh: number
  total_estimated_cost: number
  peak_power_demand_w: number
  average_power_demand_w: number
  active_warnings: number
  acknowledged_warnings: number
  overload_warnings: number
  low_power_factor_warnings: number
}

export interface HistoryPoint {
  timestamp: string
  label: string
  energy_kwh: number
  cost: number
  average_power_w: number
  peak_power_w: number
  average_power_factor: number
  average_current: number
  average_voltage: number
}

export interface HistoryResponse {
  period: HistoryPeriod
  circuit_id: string | null
  points: HistoryPoint[]
}

export interface AnalyticsLeader {
  circuit_id: string
  circuit_name: string
  value: number
  unit: string
}

export interface EnergyAnalytics {
  generated_at: string
  most_expensive_circuit: AnalyticsLeader | null
  highest_energy_circuit: AnalyticsLeader | null
  highest_peak_demand_circuit: AnalyticsLeader | null
  daily_cost_estimate: number
  monthly_bill_projection: number
  today_energy_kwh: number
  previous_day_energy_kwh: number
  day_over_day_change_percent: number | null
  average_power_demand_w: number
  peak_power_demand_w: number
}

export interface CircuitDetail {
  circuit: Circuit
  latest_reading: Reading | null
  average_power_w: number
  peak_power_w: number
  total_energy_kwh: number
  total_cost: number
  warnings: WarningEvent[]
}

export interface Device {
  device_id: string
  display_name: string
  location: string
  status: 'active' | 'inactive'
  registered_at: string
  last_seen_at: string | null
  latest_sequence: number | null
  latest_import_energy_wh: number | null
  latest_export_energy_wh: number | null
  latest_firmware_version: string | null
  latest_calibration_id: string | null
  register_max_wh: number | null
  cost_per_kwh: number
  low_voltage_threshold: number
  high_voltage_threshold: number
  high_current_threshold: number
  low_power_factor_threshold: number
  missing_sequence_threshold: number
  stale_after_seconds: number
}

export type DeviceInput = Pick<
  Device,
  | 'device_id'
  | 'display_name'
  | 'location'
  | 'register_max_wh'
  | 'cost_per_kwh'
  | 'low_voltage_threshold'
  | 'high_voltage_threshold'
  | 'high_current_threshold'
  | 'low_power_factor_threshold'
  | 'missing_sequence_threshold'
  | 'stale_after_seconds'
>

export type DeviceUpdate = Partial<
  Omit<DeviceInput, 'device_id'> & Pick<Device, 'status'>
>

export interface CalibrationProfile {
  calibration_id: string
  device_id: string
  calibration_date: string
  voltage_gain_correction: number
  current_gain_correction: number
  phase_correction_degrees: number
  power_gain_correction: number
  temperature_compensation_notes: string
  reference_instrument_notes: string
  operator_notes: string
  active_or_retired_status: 'active' | 'retired'
  created_at: string
  updated_at: string
}

export type CalibrationProfileInput = Omit<
  CalibrationProfile,
  'created_at' | 'updated_at'
>

export interface MeterReading {
  id: string
  device_id: string
  sequence: number
  timestamp: string
  received_at: string
  voltage_rms: number
  current_rms: number
  active_power_w: number
  reactive_power_var: number
  apparent_power_va: number
  power_factor: number
  frequency_hz: number
  import_energy_wh: number
  export_energy_wh: number
  interval_import_energy_wh: number
  interval_export_energy_wh: number
  interval_cost: number
  cumulative_cost: number
  calibration_id: string
  firmware_version: string
}

export interface MeterWarning {
  id: string
  device_id: string
  reading_id: string | null
  warning_type: string
  state: WarningState
  severity: 'info' | 'warning' | 'critical'
  message: string
  measured_value: number | null
  threshold_value: number | null
  triggered_at: string
  acknowledged_at: string | null
  resolved_at: string | null
}

export interface DeviceOverview {
  device: Device
  latest_reading: MeterReading | null
  active_warning_count: number
  reading_count: number
}

export interface MeterDashboardSummary {
  generated_at: string
  device_count: number
  online_device_count: number
  latest_reading: MeterReading | null
  cumulative_import_energy_wh: number
  cumulative_export_energy_wh: number
  interval_energy_wh: number
  estimated_cost: number
  active_warnings: number
  latest_calibration_id: string | null
  latest_firmware_version: string | null
}

export interface AuditLogEntry {
  id: string
  timestamp: string
  device_id: string | null
  event_type: string
  severity: 'info' | 'warning' | 'critical'
  message: string
  related_reading_id: string | null
}

export interface ReferenceMeasurement {
  timestamp: string
  reference_voltage_rms: number
  reference_current_rms: number
  reference_active_power_w: number
  reference_energy_wh: number
}

export interface ValidationTestInput {
  test_name: string
  device_id: string
  calibration_id: string
  test_date: string
  accuracy_target_percent: number
  reference_measurements: ReferenceMeasurement[]
}

export interface ValidationResult {
  id: string
  validation_test_id: string
  meter_reading_id: string
  timestamp: string
  reference_voltage_rms: number
  reference_current_rms: number
  reference_active_power_w: number
  reference_energy_wh: number
  meter_voltage_rms: number
  meter_current_rms: number
  meter_active_power_w: number
  meter_energy_wh: number
  voltage_error_percent: number
  current_error_percent: number
  active_power_error_percent: number
  energy_error_percent: number
  mean_error_percent: number
  result: 'pass' | 'fail'
}

export interface ValidationTestSummary {
  id: string
  test_name: string
  device_id: string
  calibration_id: string
  test_date: string
  accuracy_target_percent: number
  sample_count: number
  mean_error_percent: number
  worst_case_error_percent: number
  result: 'pending' | 'pass' | 'fail'
  created_at: string
}

export interface ValidationReport extends ValidationTestSummary {
  results: ValidationResult[]
}
