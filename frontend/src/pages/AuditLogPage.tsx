import { useEffect, useState } from 'react'
import { ClipboardList, Filter } from 'lucide-react'

import { energyApi } from '../api'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'
import type { AuditLogEntry } from '../types'

export function AuditLogPage() {
  const { summary, devices, lastUpdated } = useMetrology()
  const [entries, setEntries] = useState<AuditLogEntry[]>([])
  const [deviceId, setDeviceId] = useState('')
  const [eventType, setEventType] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    energyApi
      .listAuditLog(deviceId || undefined, eventType || undefined)
      .then((nextEntries) => {
        if (mounted) {
          setEntries(nextEntries)
          setError(null)
        }
      })
      .catch((caughtError: unknown) => {
        if (mounted) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load audit records.',
          )
        }
      })
    return () => {
      mounted = false
    }
  }, [deviceId, eventType])

  const eventTypes = [...new Set(entries.map((entry) => entry.event_type))]

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Traceable operations</p>
          <h1>Audit log</h1>
          <p>
            Device registration, accepted data, sequence anomalies, register
            events, calibration changes, firmware changes, validation, and
            acknowledgments.
          </p>
        </div>
        <div className="audit-filters">
          <Filter size={15} aria-hidden="true" />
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
          <select
            value={eventType}
            onChange={(event) => setEventType(event.target.value)}
          >
            <option value="">All events</option>
            {eventTypes.map((type) => (
              <option key={type} value={type}>
                {type.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </div>
      </section>
      {error && <div className="error-banner">{error}</div>}

      <section className="panel audit-timeline">
        <div className="panel-heading">
          <div>
            <p className="eyebrow">Append-only operational history</p>
            <h2>{entries.length} audit events</h2>
          </div>
          <ClipboardList size={20} className="section-icon" aria-hidden="true" />
        </div>
        <div className="audit-list">
          {entries.map((entry) => (
            <article className="audit-entry" key={entry.id}>
              <span className={`audit-dot audit-dot--${entry.severity}`} />
              <div>
                <div className="audit-entry-heading">
                  <strong>{entry.event_type.replaceAll('_', ' ')}</strong>
                  <span className={`badge badge--${entry.severity}`}>
                    {entry.severity}
                  </span>
                </div>
                <p>{entry.message}</p>
                <small>
                  {new Date(entry.timestamp).toLocaleString()} ·{' '}
                  {entry.device_id ?? 'system'}
                  {entry.related_reading_id
                    ? ` · reading ${entry.related_reading_id.slice(0, 8)}`
                    : ''}
                </small>
              </div>
            </article>
          ))}
        </div>
      </section>
    </MetrologyShell>
  )
}
