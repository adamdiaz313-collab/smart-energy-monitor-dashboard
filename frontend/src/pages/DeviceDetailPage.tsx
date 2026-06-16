import { useState } from 'react'
import type { FormEvent } from 'react'
import {
  Activity,
  ArrowLeft,
  BatteryCharging,
  CircleDollarSign,
  Gauge,
  Radio,
  RotateCw,
  Sigma,
  Waves,
} from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { energyApi } from '../api'
import { MeterWarningPanel } from '../components/MeterWarningPanel'
import { MetricCard } from '../components/MetricCard'
import { MetrologyCharts } from '../components/MetrologyCharts'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'
import type { Device, DeviceUpdate } from '../types'

function settingsFromDevice(device: Device): DeviceUpdate {
  return {
    cost_per_kwh: device.cost_per_kwh,
    low_voltage_threshold: device.low_voltage_threshold,
    high_voltage_threshold: device.high_voltage_threshold,
    high_current_threshold: device.high_current_threshold,
    low_power_factor_threshold: device.low_power_factor_threshold,
    missing_sequence_threshold: device.missing_sequence_threshold,
    stale_after_seconds: device.stale_after_seconds,
  }
}

export function DeviceDetailPage() {
  const { deviceId } = useParams()
  const {
    summary,
    devices,
    readings,
    warnings,
    isLoading,
    isWorking,
    error,
    lastUpdated,
    refresh,
    acknowledgeWarning,
  } = useMetrology(deviceId)
  const overview = devices.find(
    (item) => item.device.device_id === deviceId,
  )
  const [settings, setSettings] = useState<DeviceUpdate | null>(null)
  const [saveError, setSaveError] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!deviceId || !overview) return
    setIsSaving(true)
    setSaveError(null)
    try {
      await energyApi.updateDevice(
        deviceId,
        settings ?? settingsFromDevice(overview.device),
      )
      await refresh()
    } catch (caughtError) {
      setSaveError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to update device thresholds.',
      )
    } finally {
      setIsSaving(false)
    }
  }

  if (isLoading && !overview) {
    return (
      <main className="loading-screen">
        <div className="brand-mark">
          <Radio size={22} aria-hidden="true" />
        </div>
        <h1>Loading device record</h1>
      </main>
    )
  }

  if (!overview) {
    return (
      <main className="loading-screen">
        <h1>Device unavailable</h1>
        <p>{error ?? 'The requested meter is not registered.'}</p>
        <Link className="button button--primary" to="/devices">
          Return to devices
        </Link>
      </main>
    )
  }

  const reading = overview.latest_reading
  const device = overview.device
  const formSettings = settings ?? settingsFromDevice(device)

  function updateSetting(update: DeviceUpdate) {
    setSettings((current) => ({
      ...(current ?? settingsFromDevice(device)),
      ...update,
    }))
  }

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <Link className="back-link" to="/devices">
        <ArrowLeft size={15} aria-hidden="true" />
        Back to devices
      </Link>
      <section className="circuit-detail-hero">
        <div>
          <p className="eyebrow">Calibrated device record</p>
          <h1>{overview.device.display_name}</h1>
          <p>
            {overview.device.device_id} ·{' '}
            {overview.device.location || 'Location not assigned'}
          </p>
        </div>
        <div className="threshold-summary">
          <span>Sequence {reading?.sequence ?? '—'}</span>
          <span>{reading?.calibration_id ?? 'No calibration'}</span>
          <span>Firmware {reading?.firmware_version ?? 'unknown'}</span>
        </div>
      </section>

      {(error || saveError) && (
        <div className="error-banner">{error ?? saveError}</div>
      )}

      <section className="metrics-grid metrology-metrics">
        <MetricCard
          label="RMS voltage"
          value={`${reading?.voltage_rms.toFixed(2) ?? '0.00'} V`}
          detail="Latest calibrated sample"
          icon={Waves}
          accent="teal"
        />
        <MetricCard
          label="RMS current"
          value={`${reading?.current_rms.toFixed(3) ?? '0.000'} A`}
          detail="Latest calibrated sample"
          icon={Activity}
          accent="blue"
        />
        <MetricCard
          label="Active power"
          value={`${reading?.active_power_w.toFixed(1) ?? '0.0'} W`}
          detail="Useful power"
          icon={Activity}
          accent="purple"
        />
        <MetricCard
          label="Reactive power"
          value={`${reading?.reactive_power_var.toFixed(1) ?? '0.0'} var`}
          detail="Reactive component"
          icon={RotateCw}
          accent="amber"
        />
        <MetricCard
          label="Apparent power"
          value={`${reading?.apparent_power_va.toFixed(1) ?? '0.0'} VA`}
          detail="Total RMS demand"
          icon={Sigma}
          accent="green"
        />
        <MetricCard
          label="Power factor"
          value={reading?.power_factor.toFixed(3) ?? '0.000'}
          detail="Active / apparent"
          icon={Gauge}
          accent="rose"
        />
        <MetricCard
          label="Frequency"
          value={`${reading?.frequency_hz.toFixed(3) ?? '0.000'} Hz`}
          detail="Meter frequency"
          icon={Radio}
          accent="teal"
        />
        <MetricCard
          label="Imported energy"
          value={`${((reading?.import_energy_wh ?? 0) / 1000).toFixed(3)} kWh`}
          detail="Cumulative register"
          icon={BatteryCharging}
          accent="green"
        />
        <MetricCard
          label="Interval energy"
          value={`${reading?.interval_import_energy_wh.toFixed(4) ?? '0.0000'} Wh`}
          detail="Register delta"
          icon={Activity}
          accent="blue"
        />
        <MetricCard
          label="Estimated cost"
          value={`$${reading?.cumulative_cost.toFixed(2) ?? '0.00'}`}
          detail={`$${overview.device.cost_per_kwh.toFixed(3)} / kWh`}
          icon={CircleDollarSign}
          accent="rose"
        />
      </section>

      <div className="detail-live-grid">
        <section className="panel settings-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Persistent configuration</p>
              <h2>Warning thresholds</h2>
            </div>
          </div>
          <form className="settings-grid" onSubmit={handleSubmit}>
            <label className="form-field">
              <span>Low voltage (V)</span>
              <input
                type="number"
                step="0.1"
                value={formSettings.low_voltage_threshold}
                onChange={(event) =>
                  updateSetting({
                    low_voltage_threshold: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>High voltage (V)</span>
              <input
                type="number"
                step="0.1"
                value={formSettings.high_voltage_threshold}
                onChange={(event) =>
                  updateSetting({
                    high_voltage_threshold: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>High current (A)</span>
              <input
                type="number"
                step="0.1"
                value={formSettings.high_current_threshold}
                onChange={(event) =>
                  updateSetting({
                    high_current_threshold: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>Minimum power factor</span>
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={formSettings.low_power_factor_threshold}
                onChange={(event) =>
                  updateSetting({
                    low_power_factor_threshold: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>Missing sequence threshold</span>
              <input
                type="number"
                min="1"
                step="1"
                value={formSettings.missing_sequence_threshold}
                onChange={(event) =>
                  updateSetting({
                    missing_sequence_threshold: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>Stale data timeout (seconds)</span>
              <input
                type="number"
                min="5"
                step="1"
                value={formSettings.stale_after_seconds}
                onChange={(event) =>
                  updateSetting({
                    stale_after_seconds: Number(event.target.value),
                  })
                }
              />
            </label>
            <label className="form-field">
              <span>Cost per kWh</span>
              <input
                type="number"
                min="0"
                step="0.001"
                value={formSettings.cost_per_kwh}
                onChange={(event) =>
                  updateSetting({
                    cost_per_kwh: Number(event.target.value),
                  })
                }
              />
            </label>
            <div className="settings-actions">
              <button
                className="button button--primary"
                type="submit"
                disabled={isSaving}
              >
                {isSaving ? 'Saving...' : 'Save thresholds'}
              </button>
            </div>
          </form>
        </section>
        <MeterWarningPanel
          warnings={warnings}
          isWorking={isWorking}
          onAcknowledge={acknowledgeWarning}
        />
      </div>

      <MetrologyCharts
        readings={readings}
        title={`${overview.device.display_name} history`}
      />
    </MetrologyShell>
  )
}
