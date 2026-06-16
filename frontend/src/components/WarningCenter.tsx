import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Clock3,
} from 'lucide-react'

import type { WarningEvent } from '../types'

interface WarningCenterProps {
  warnings: WarningEvent[]
  onAcknowledge: (id: string) => void
  compact?: boolean
}

const LABELS = {
  current_overload: 'Current overload',
  power_overload: 'Power overload',
  low_power_factor: 'Low power factor',
}

export function WarningCenter({
  warnings,
  onAcknowledge,
  compact = false,
}: WarningCenterProps) {
  const visibleWarnings = compact ? warnings.slice(0, 5) : warnings

  return (
    <section className="panel warning-center">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Event management</p>
          <h2>Warning history</h2>
        </div>
        <span className="warning-count">{warnings.length}</span>
      </div>

      <div className="warning-list">
        {visibleWarnings.length === 0 && (
          <div className="warning-empty">
            <CheckCircle2 size={20} aria-hidden="true" />
            <div>
              <strong>No warning events</strong>
              <p>All monitored values are inside their configured limits.</p>
            </div>
          </div>
        )}

        {visibleWarnings.map((warning) => (
          <article
            className={`warning-item warning-item--${warning.state}`}
            key={warning.id}
          >
            <span className="warning-symbol">
              {warning.state === 'resolved' ? (
                <CheckCircle2 size={17} aria-hidden="true" />
              ) : (
                <AlertTriangle size={17} aria-hidden="true" />
              )}
            </span>
            <div className="warning-copy">
              <div>
                <strong>{LABELS[warning.warning_type]}</strong>
                <span className={`warning-state warning-state--${warning.state}`}>
                  {warning.state}
                </span>
              </div>
              <p>
                {warning.circuit_name}: {warning.message}
              </p>
              <small>
                <Clock3 size={11} aria-hidden="true" />
                {new Date(warning.triggered_at).toLocaleString()}
              </small>
            </div>
            {warning.state === 'active' && (
              <button
                className="button button--small"
                type="button"
                onClick={() => onAcknowledge(warning.id)}
              >
                <Check size={13} aria-hidden="true" />
                Acknowledge
              </button>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}
