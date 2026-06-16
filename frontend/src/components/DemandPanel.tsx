import { Activity, AlertTriangle, Gauge, ShieldCheck } from 'lucide-react'

import type { DashboardSummary } from '../types'

interface DemandPanelProps {
  summary: DashboardSummary
}

function formatPower(value: number) {
  return value >= 1_000
    ? `${(value / 1_000).toFixed(2)} kW`
    : `${value.toFixed(0)} W`
}

export function DemandPanel({ summary }: DemandPanelProps) {
  const warningCount =
    summary.active_warnings + summary.acknowledged_warnings

  return (
    <section className="panel demand-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">System health</p>
          <h2>Demand snapshot</h2>
        </div>
        <div className={`health-icon ${warningCount ? 'health-icon--warning' : ''}`}>
          {warningCount ? (
            <AlertTriangle size={20} aria-hidden="true" />
          ) : (
            <ShieldCheck size={20} aria-hidden="true" />
          )}
        </div>
      </div>

      <dl className="demand-list">
        <div>
          <dt>
            <Gauge size={16} aria-hidden="true" />
            Peak demand
          </dt>
          <dd>{formatPower(summary.peak_power_demand_w)}</dd>
        </div>
        <div>
          <dt>
            <Activity size={16} aria-hidden="true" />
            Average demand
          </dt>
          <dd>{formatPower(summary.average_power_demand_w)}</dd>
        </div>
      </dl>

      <div className={`health-state ${warningCount ? 'health-state--warning' : ''}`}>
        <span className="health-state-dot" />
        <div>
          <strong>
            {warningCount ? `${warningCount} open warning${warningCount > 1 ? 's' : ''}` : 'All circuits normal'}
          </strong>
          <p>
            {warningCount
              ? 'Review highlighted circuits below.'
              : 'No overload or power factor issues detected.'}
          </p>
        </div>
      </div>
    </section>
  )
}
