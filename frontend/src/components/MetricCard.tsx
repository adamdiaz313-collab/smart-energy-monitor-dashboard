import type { LucideIcon } from 'lucide-react'

interface MetricCardProps {
  label: string
  value: string
  detail: string
  icon: LucideIcon
  accent: 'teal' | 'blue' | 'purple' | 'amber' | 'green' | 'rose'
}

export function MetricCard({
  label,
  value,
  detail,
  icon: Icon,
  accent,
}: MetricCardProps) {
  return (
    <article className="metric-card">
      <div className={`metric-icon metric-icon--${accent}`}>
        <Icon size={19} strokeWidth={2.2} aria-hidden="true" />
      </div>
      <div className="metric-content">
        <p className="metric-label">{label}</p>
        <p className="metric-value">{value}</p>
        <p className="metric-detail">{detail}</p>
      </div>
    </article>
  )
}
