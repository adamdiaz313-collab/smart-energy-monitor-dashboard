import { useState } from 'react'

import { MetrologyCharts } from '../components/MetrologyCharts'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'

export function EnergyHistoryPage() {
  const [deviceId, setDeviceId] = useState('')
  const { summary, devices, readings, error, lastUpdated } = useMetrology(
    deviceId || undefined,
  )

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Persistent time series</p>
          <h1>Energy history</h1>
          <p>
            Inspect power, current, power factor, cumulative energy, and
            register-derived interval energy.
          </p>
        </div>
        <label className="inline-filter">
          <span>Device</span>
          <select
            value={deviceId}
            onChange={(event) => setDeviceId(event.target.value)}
          >
            <option value="">All devices</option>
            {devices.map((item) => (
              <option
                key={item.device.device_id}
                value={item.device.device_id}
              >
                {item.device.display_name}
              </option>
            ))}
          </select>
        </label>
      </section>
      {error && <div className="error-banner">{error}</div>}
      <MetrologyCharts
        readings={readings}
        title={
          deviceId
            ? `${deviceId} historical metrology`
            : 'Fleet historical metrology'
        }
      />
    </MetrologyShell>
  )
}
