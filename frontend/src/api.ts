import type {
  Circuit,
  CircuitDetail,
  CircuitInput,
  CalibrationProfile,
  CalibrationProfileInput,
  Device,
  DeviceInput,
  DeviceOverview,
  DeviceUpdate,
  DashboardSummary,
  EnergyAnalytics,
  HistoryPeriod,
  HistoryResponse,
  MeterDashboardSummary,
  MeterReading,
  MeterWarning,
  AuditLogEntry,
  Reading,
  SimulationMode,
  SimulationStatus,
  UserSettings,
  ValidationReport,
  ValidationTestInput,
  ValidationTestSummary,
  WarningEvent,
  WarningState,
} from './types'

export const API_BASE_URL =
  import.meta.env.VITE_API_URL ??
  (import.meta.env.DEV ? 'http://127.0.0.1:8001' : '')

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
    ...options,
  })

  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as {
      detail?: string
    } | null
    throw new Error(payload?.detail ?? `Request failed: ${response.status}`)
  }

  return response.json() as Promise<T>
}

export const energyApi = {
  getMetrologySummary: () =>
    request<MeterDashboardSummary>('/api/metrology-summary'),
  listDevices: () => request<Device[]>('/api/devices'),
  listDeviceOverviews: () =>
    request<DeviceOverview[]>('/api/devices/overview'),
  getDeviceOverview: (id: string) =>
    request<DeviceOverview>(`/api/devices/${id}/overview`),
  registerDevice: (data: DeviceInput) =>
    request<Device>('/api/devices', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateDevice: (id: string, data: DeviceUpdate) =>
    request<Device>(`/api/devices/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  listMeterReadings: (deviceId?: string, limit = 500) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (deviceId) params.set('device_id', deviceId)
    return request<MeterReading[]>(`/api/meter-readings?${params}`)
  },
  listCalibrations: (deviceId?: string) => {
    const params = new URLSearchParams()
    if (deviceId) params.set('device_id', deviceId)
    const query = params.size ? `?${params}` : ''
    return request<CalibrationProfile[]>(
      `/api/calibration-profiles${query}`,
    )
  },
  createCalibration: (data: CalibrationProfileInput) =>
    request<CalibrationProfile>('/api/calibration-profiles', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateCalibration: (
    id: string,
    data: Partial<CalibrationProfileInput>,
  ) =>
    request<CalibrationProfile>(`/api/calibration-profiles/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
  listAuditLog: (deviceId?: string, eventType?: string, limit = 500) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (deviceId) params.set('device_id', deviceId)
    if (eventType) params.set('event_type', eventType)
    return request<AuditLogEntry[]>(`/api/audit-log?${params}`)
  },
  listMeterWarnings: (deviceId?: string, state?: WarningState) => {
    const params = new URLSearchParams()
    if (deviceId) params.set('device_id', deviceId)
    if (state) params.set('state', state)
    const query = params.size ? `?${params}` : ''
    return request<MeterWarning[]>(`/api/meter-warnings${query}`)
  },
  acknowledgeMeterWarning: (id: string) =>
    request<MeterWarning>(`/api/meter-warnings/${id}/acknowledge`, {
      method: 'POST',
    }),
  listValidationTests: () =>
    request<ValidationTestSummary[]>('/api/validation-tests'),
  getValidationReport: (id: string) =>
    request<ValidationReport>(`/api/validation-tests/${id}`),
  createValidationTest: (data: ValidationTestInput) =>
    request<ValidationReport>('/api/validation-tests', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  createValidationTestFromCsv: (
    metadata: Omit<ValidationTestInput, 'reference_measurements'>,
    csv: string,
  ) => {
    const params = new URLSearchParams({
      test_name: metadata.test_name,
      device_id: metadata.device_id,
      calibration_id: metadata.calibration_id,
      test_date: metadata.test_date,
      accuracy_target_percent: String(metadata.accuracy_target_percent),
    })
    return request<ValidationReport>(`/api/validation-tests/csv?${params}`, {
      method: 'POST',
      headers: { 'Content-Type': 'text/csv' },
      body: csv,
    })
  },
  listCircuits: () => request<Circuit[]>('/api/circuits'),
  getCircuitDetail: (id: string) =>
    request<CircuitDetail>(`/api/circuits/${id}/detail`),
  listReadings: (circuitId?: string, limit = 300) => {
    const params = new URLSearchParams({ limit: String(limit) })
    if (circuitId) params.set('circuit_id', circuitId)
    return request<Reading[]>(`/api/readings?${params}`)
  },
  getSummary: () => request<DashboardSummary>('/api/summary'),
  getAnalytics: () => request<EnergyAnalytics>('/api/analytics'),
  getHistory: (period: HistoryPeriod, circuitId?: string) => {
    const params = new URLSearchParams({ period })
    if (circuitId) params.set('circuit_id', circuitId)
    return request<HistoryResponse>(`/api/history?${params}`)
  },
  listWarnings: (state?: WarningState, circuitId?: string) => {
    const params = new URLSearchParams()
    if (state) params.set('state', state)
    if (circuitId) params.set('circuit_id', circuitId)
    const query = params.size ? `?${params}` : ''
    return request<WarningEvent[]>(`/api/warnings${query}`)
  },
  acknowledgeWarning: (id: string) =>
    request<WarningEvent>(`/api/warnings/${id}/acknowledge`, {
      method: 'POST',
    }),
  getSettings: () => request<UserSettings>('/api/settings'),
  updateSettings: (settings: UserSettings) =>
    request<UserSettings>('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    }),
  getSimulationStatus: () =>
    request<SimulationStatus>('/api/simulation/status'),
  tickSimulation: () =>
    request<Reading[]>('/api/simulation/tick', { method: 'POST' }),
  pauseSimulation: () =>
    request<SimulationStatus>('/api/simulation/pause', { method: 'POST' }),
  resumeSimulation: () =>
    request<SimulationStatus>('/api/simulation/resume', { method: 'POST' }),
  resetSimulation: () =>
    request<SimulationStatus>('/api/simulation/reset', { method: 'POST' }),
  configureSimulation: (mode: SimulationMode, speedMultiplier: number) =>
    request<SimulationStatus>('/api/simulation/configure', {
      method: 'PUT',
      body: JSON.stringify({
        mode,
        speed_multiplier: speedMultiplier,
      }),
    }),
  generateReading: () =>
    request<Reading[]>('/api/simulate', {
      method: 'POST',
      body: JSON.stringify({ interval_minutes: 1 }),
    }),
  addCircuit: (data: CircuitInput) =>
    request<Circuit>('/api/circuits', {
      method: 'POST',
      body: JSON.stringify(data),
    }),
  updateCircuit: (id: string, data: CircuitInput) =>
    request<Circuit>(`/api/circuits/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    }),
}
