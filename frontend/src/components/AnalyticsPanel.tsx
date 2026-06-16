import {
  Banknote,
  BatteryCharging,
  CalendarDays,
  CircleDollarSign,
  TrendingDown,
  TrendingUp,
  Trophy,
  Zap,
} from 'lucide-react'
import { Link } from 'react-router-dom'

import type { AnalyticsLeader, EnergyAnalytics } from '../types'

interface AnalyticsPanelProps {
  analytics: EnergyAnalytics
}

function formatLeader(leader: AnalyticsLeader | null) {
  if (!leader) return 'No data'
  if (leader.unit === 'USD') return `$${leader.value.toFixed(2)}`
  if (leader.unit === 'kWh') return `${leader.value.toFixed(1)} kWh`
  return leader.value >= 1000
    ? `${(leader.value / 1000).toFixed(2)} kW`
    : `${leader.value.toFixed(0)} W`
}

export function AnalyticsPanel({ analytics }: AnalyticsPanelProps) {
  const comparison = analytics.day_over_day_change_percent
  const ComparisonIcon =
    comparison !== null && comparison > 0 ? TrendingUp : TrendingDown

  const leaders = [
    {
      label: 'Most expensive',
      icon: CircleDollarSign,
      leader: analytics.most_expensive_circuit,
    },
    {
      label: 'Highest energy',
      icon: BatteryCharging,
      leader: analytics.highest_energy_circuit,
    },
    {
      label: 'Highest peak',
      icon: Trophy,
      leader: analytics.highest_peak_demand_circuit,
    },
  ]

  return (
    <section className="panel product-analytics">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Energy intelligence</p>
          <h2>Cost and demand analytics</h2>
        </div>
        <Zap size={20} className="section-icon" aria-hidden="true" />
      </div>

      <div className="analytics-leaders">
        {leaders.map(({ label, icon: Icon, leader }) => (
          <article key={label}>
            <span>
              <Icon size={16} aria-hidden="true" />
            </span>
            <div>
              <small>{label}</small>
              {leader ? (
                <Link to={`/circuits/${leader.circuit_id}`}>
                  {leader.circuit_name}
                </Link>
              ) : (
                <strong>No data</strong>
              )}
              <p>{formatLeader(leader)}</p>
            </div>
          </article>
        ))}
      </div>

      <div className="analytics-estimates">
        <article>
          <Banknote size={17} aria-hidden="true" />
          <span>
            <small>Daily cost estimate</small>
            <strong>${analytics.daily_cost_estimate.toFixed(2)}</strong>
          </span>
        </article>
        <article>
          <CalendarDays size={17} aria-hidden="true" />
          <span>
            <small>Monthly projection</small>
            <strong>${analytics.monthly_bill_projection.toFixed(2)}</strong>
          </span>
        </article>
        <article>
          <ComparisonIcon size={17} aria-hidden="true" />
          <span>
            <small>Today vs previous day</small>
            <strong>
              {comparison === null
                ? 'Building baseline'
                : `${comparison >= 0 ? '+' : ''}${comparison.toFixed(1)}%`}
            </strong>
          </span>
        </article>
      </div>
    </section>
  )
}
