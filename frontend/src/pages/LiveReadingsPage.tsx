import { Radio } from 'lucide-react'

import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'

export function LiveReadingsPage() {
  const { summary, readings, error, lastUpdated } = useMetrology()

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Immutable meter stream</p>
          <h1>Live meter readings</h1>
          <p>
            Most recent calibrated samples exactly as accepted by the
            metrology API.
          </p>
        </div>
        <span className="live-page-indicator">
          <Radio size={15} aria-hidden="true" />
          Refreshing every 3 seconds
        </span>
      </section>
      {error && <div className="error-banner">{error}</div>}

      <section className="panel table-panel">
        <div className="panel-heading table-heading">
          <div>
            <p className="eyebrow">POST /api/meter-readings</p>
            <h2>Accepted metrology records</h2>
          </div>
          <span className="table-caption">{readings.length} records shown</span>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Device</th>
                <th>Sequence</th>
                <th>Voltage</th>
                <th>Current</th>
                <th>Active</th>
                <th>Reactive</th>
                <th>Apparent</th>
                <th>PF</th>
                <th>Frequency</th>
                <th>Interval Wh</th>
                <th>Import Wh</th>
                <th>Calibration</th>
                <th>Firmware</th>
              </tr>
            </thead>
            <tbody>
              {readings.map((reading) => (
                <tr key={reading.id}>
                  <td>{new Date(reading.timestamp).toLocaleString()}</td>
                  <td>{reading.device_id}</td>
                  <td className="mono-cell">{reading.sequence}</td>
                  <td>{reading.voltage_rms.toFixed(2)} V</td>
                  <td>{reading.current_rms.toFixed(3)} A</td>
                  <td>{reading.active_power_w.toFixed(1)} W</td>
                  <td>{reading.reactive_power_var.toFixed(1)} var</td>
                  <td>{reading.apparent_power_va.toFixed(1)} VA</td>
                  <td>{reading.power_factor.toFixed(3)}</td>
                  <td>{reading.frequency_hz.toFixed(3)} Hz</td>
                  <td>{reading.interval_import_energy_wh.toFixed(4)}</td>
                  <td>{reading.import_energy_wh.toFixed(3)}</td>
                  <td>{reading.calibration_id}</td>
                  <td>{reading.firmware_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </MetrologyShell>
  )
}
