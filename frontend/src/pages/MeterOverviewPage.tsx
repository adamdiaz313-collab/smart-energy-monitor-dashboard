import {
  Activity,
  AlertTriangle,
  Ampersand,
  BadgeCheck,
  BatteryCharging,
  CircleDollarSign,
  Cpu,
  Gauge,
  Radio,
  RotateCw,
  Sigma,
  Waves,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import { MeterWarningPanel } from '../components/MeterWarningPanel'
import { MetricCard } from '../components/MetricCard'
import { MetrologyCharts } from '../components/MetrologyCharts'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'

function formatPower(value: number) {
  return value >= 1_000
    ? `${(value / 1_000).toFixed(2)} kW`
    : `${value.toFixed(1)} W`
}

export function MeterOverviewPage() {
  const {
    summary,
    devices,
    readings,
    warnings,
    isLoading,
    isWorking,
    error,
    lastUpdated,
    acknowledgeWarning,
  } = useMetrology()
  const latest = summary?.latest_reading

  if (isLoading && !summary) {
    return (
      <main className="loading-screen">
        <div className="brand-mark">
          <Radio size={22} aria-hidden="true" />
        </div>
        <h1>Loading calibrated meter records</h1>
      </main>
    )
  }

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Monitoring-grade software layer</p>
          <h1>Meter operations overview</h1>
          <p>
            Calibrated results, cumulative registers, data quality, and
            traceable validation in one operational view.
          </p>
        </div>
        <div className="dashboard-actions">
          <Link className="button button--secondary" to="/live">
            <Radio size={16} aria-hidden="true" />
            Live readings
          </Link>
          <Link className="button button--primary" to="/validation">
            <BadgeCheck size={16} aria-hidden="true" />
            Run validation
          </Link>
        </div>
      </section>

      {error && <div className="error-banner">{error}</div>}

      <section className="metrics-grid metrology-metrics">
        <MetricCard
          label="RMS voltage"
          value={`${latest?.voltage_rms.toFixed(2) ?? '0.00'} V`}
          detail="Calibrated RMS result"
          icon={Waves}
          accent="teal"
        />
        <MetricCard
          label="RMS current"
          value={`${latest?.current_rms.toFixed(3) ?? '0.000'} A`}
          detail="Calibrated RMS result"
          icon={Ampersand}
          accent="blue"
        />
        <MetricCard
          label="Active power"
          value={formatPower(latest?.active_power_w ?? 0)}
          detail="Useful real power"
          icon={Activity}
          accent="purple"
        />
        <MetricCard
          label="Reactive power"
          value={`${latest?.reactive_power_var.toFixed(1) ?? '0.0'} var`}
          detail="Reactive component"
          icon={RotateCw}
          accent="amber"
        />
        <MetricCard
          label="Apparent power"
          value={`${latest?.apparent_power_va.toFixed(1) ?? '0.0'} VA`}
          detail="RMS voltage × current"
          icon={Sigma}
          accent="green"
        />
        <MetricCard
          label="Power factor"
          value={latest?.power_factor.toFixed(3) ?? '0.000'}
          detail="Active / apparent power"
          icon={Gauge}
          accent="rose"
        />
        <MetricCard
          label="Frequency"
          value={`${latest?.frequency_hz.toFixed(3) ?? '0.000'} Hz`}
          detail="Meter frequency estimate"
          icon={Radio}
          accent="teal"
        />
        <MetricCard
          label="Imported energy"
          value={`${(
            (summary?.cumulative_import_energy_wh ?? 0) / 1000
          ).toFixed(3)} kWh`}
          detail="Cumulative meter register"
          icon={BatteryCharging}
          accent="green"
        />
        <MetricCard
          label="Interval energy"
          value={`${summary?.interval_energy_wh.toFixed(4) ?? '0.0000'} Wh`}
          detail="Delta from prior register"
          icon={Activity}
          accent="blue"
        />
        <MetricCard
          label="Estimated cost"
          value={`$${summary?.estimated_cost.toFixed(2) ?? '0.00'}`}
          detail="Accumulated imported energy"
          icon={CircleDollarSign}
          accent="rose"
        />
        <MetricCard
          label="Active warnings"
          value={String(summary?.active_warnings ?? 0)}
          detail="Active or acknowledged"
          icon={AlertTriangle}
          accent="amber"
        />
        <MetricCard
          label="Meter identity"
          value={summary?.latest_calibration_id ?? 'No profile'}
          detail={`FW ${summary?.latest_firmware_version ?? 'unknown'}`}
          icon={Cpu}
          accent="purple"
        />
      </section>

      <div className="operations-grid overview-operations">
        <section className="panel table-panel">
          <div className="panel-heading table-heading">
            <div>
              <p className="eyebrow">Registered fleet</p>
              <h2>Device overview</h2>
            </div>
            <Link className="button button--small" to="/devices">
              Manage devices
            </Link>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Device</th>
                  <th>Status</th>
                  <th>Sequence</th>
                  <th>Power</th>
                  <th>Calibration</th>
                  <th>Warnings</th>
                </tr>
              </thead>
              <tbody>
                {devices.map((item) => (
                  <tr key={item.device.device_id}>
                    <td>
                      <Link
                        className="circuit-link"
                        to={`/devices/${item.device.device_id}`}
                      >
                        {item.device.display_name}
                      </Link>
                      <small className="table-subtext">
                        {item.device.device_id}
                      </small>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          item.latest_reading
                            ? 'badge--normal'
                            : 'badge--warning'
                        }`}
                      >
                        {item.latest_reading ? 'Reporting' : 'No data'}
                      </span>
                    </td>
                    <td>{item.latest_reading?.sequence ?? '—'}</td>
                    <td>
                      {formatPower(item.latest_reading?.active_power_w ?? 0)}
                    </td>
                    <td>
                      {item.latest_reading?.calibration_id ?? '—'}
                    </td>
                    <td>{item.active_warning_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <MeterWarningPanel
          warnings={warnings}
          isWorking={isWorking}
          onAcknowledge={acknowledgeWarning}
        />
      </div>

      <MetrologyCharts readings={readings} title="Fleet metrology trends" />

      <div className="prototype-notice">
        <BadgeCheck size={18} aria-hidden="true" />
        <p>
          <strong>Educational monitoring-grade prototype.</strong> This
          software is not a certified revenue-grade meter and is not approved
          for customer billing.
        </p>
      </div>
    </MetrologyShell>
  )
}
