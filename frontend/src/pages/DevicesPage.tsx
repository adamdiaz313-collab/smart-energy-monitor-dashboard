import { Activity, ArrowRight, Cpu, MapPin, Radio } from 'lucide-react'
import { Link } from 'react-router-dom'

import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'

export function DevicesPage() {
  const { summary, devices, error, lastUpdated } = useMetrology()

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Meter fleet</p>
          <h1>Device overview</h1>
          <p>
            Registered meters, active calibration lineage, firmware identity,
            data freshness, and warning state.
          </p>
        </div>
      </section>
      {error && <div className="error-banner">{error}</div>}

      <section className="device-card-grid">
        {devices.map((item) => (
          <article className="panel device-card" key={item.device.device_id}>
            <div className="device-card-heading">
              <span className="health-icon">
                <Cpu size={18} aria-hidden="true" />
              </span>
              <div>
                <h2>{item.device.display_name}</h2>
                <p>{item.device.device_id}</p>
              </div>
              <span
                className={`badge ${
                  item.latest_reading ? 'badge--normal' : 'badge--warning'
                }`}
              >
                {item.latest_reading ? 'Reporting' : 'No data'}
              </span>
            </div>
            <dl className="device-facts">
              <div>
                <dt><MapPin size={13} aria-hidden="true" />Location</dt>
                <dd>{item.device.location || 'Not assigned'}</dd>
              </div>
              <div>
                <dt><Radio size={13} aria-hidden="true" />Last sequence</dt>
                <dd>{item.latest_reading?.sequence ?? '—'}</dd>
              </div>
              <div>
                <dt><Activity size={13} aria-hidden="true" />Active power</dt>
                <dd>
                  {item.latest_reading?.active_power_w.toFixed(1) ?? '0.0'} W
                </dd>
              </div>
              <div>
                <dt>Calibration</dt>
                <dd>{item.device.latest_calibration_id ?? 'None'}</dd>
              </div>
              <div>
                <dt>Firmware</dt>
                <dd>{item.device.latest_firmware_version ?? 'Unknown'}</dd>
              </div>
              <div>
                <dt>Preserved readings</dt>
                <dd>{item.reading_count.toLocaleString()}</dd>
              </div>
            </dl>
            <div className="device-card-footer">
              <span>
                {item.active_warning_count} open warning
                {item.active_warning_count === 1 ? '' : 's'}
              </span>
              <Link
                className="button button--small"
                to={`/devices/${item.device.device_id}`}
              >
                Open device <ArrowRight size={13} aria-hidden="true" />
              </Link>
            </div>
          </article>
        ))}
      </section>
    </MetrologyShell>
  )
}
