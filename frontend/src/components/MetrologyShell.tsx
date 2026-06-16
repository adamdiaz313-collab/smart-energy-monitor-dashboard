import type { ReactNode } from 'react'

import type { MeterDashboardSummary } from '../types'
import { AppHeader } from './AppHeader'

interface MetrologyShellProps {
  summary: MeterDashboardSummary | null
  lastUpdated: Date | null
  children: ReactNode
}

export function MetrologyShell({
  summary,
  lastUpdated,
  children,
}: MetrologyShellProps) {
  return (
    <div className="app-shell">
      <AppHeader
        onlineDevices={summary?.online_device_count}
        deviceCount={summary?.device_count}
        lastUpdated={lastUpdated}
      />
      <main className="dashboard">{children}</main>
      <footer>
        <span>Smart Energy Metrology Platform</span>
        <span>Calibrated results + SQLite lineage + validation</span>
      </footer>
    </div>
  )
}
