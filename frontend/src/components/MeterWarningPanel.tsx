import { AlertTriangle, CheckCircle2 } from 'lucide-react'

import type { MeterWarning } from '../types'

interface MeterWarningPanelProps {
  warnings: MeterWarning[]
  onAcknowledge?: (id: string) => void
  isWorking?: boolean
}

export function MeterWarningPanel({
  warnings,
  onAcknowledge,
  isWorking = false,
}: MeterWarningPanelProps) {
  const openWarnings = warnings.filter(
    (warning) => warning.state !== 'resolved',
  )

  return (
    <section className="panel warning-center">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Device safeguards</p>
          <h2>Active warnings</h2>
        </div>
        <span className="warning-count">{openWarnings.length}</span>
      </div>
      <div className="warning-list">
        {!openWarnings.length && (
          <div className="warning-empty">
            <CheckCircle2 size={20} aria-hidden="true" />
            <div>
              <strong>No active metrology warnings</strong>
              <p>Device data and configured thresholds look healthy.</p>
            </div>
          </div>
        )}
        {openWarnings.slice(0, 8).map((warning) => (
          <article
            className={`warning-item warning-item--${warning.state}`}
            key={warning.id}
          >
            <span className="warning-symbol">
              <AlertTriangle size={16} aria-hidden="true" />
            </span>
            <div className="warning-copy">
              <div>
                <strong>
                  {warning.warning_type.replaceAll('_', ' ')}
                </strong>
                <span
                  className={`warning-state warning-state--${warning.state}`}
                >
                  {warning.state}
                </span>
              </div>
              <p>{warning.message}</p>
              <small>
                {warning.device_id} ·{' '}
                {new Date(warning.triggered_at).toLocaleString()}
              </small>
            </div>
            {warning.state === 'active' && onAcknowledge && (
              <button
                className="button button--small"
                type="button"
                disabled={isWorking}
                onClick={() => onAcknowledge(warning.id)}
              >
                Acknowledge
              </button>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}
