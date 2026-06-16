import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'

import './App.css'

const MeterOverviewPage = lazy(() =>
  import('./pages/MeterOverviewPage').then((module) => ({
    default: module.MeterOverviewPage,
  })),
)
const DevicesPage = lazy(() =>
  import('./pages/DevicesPage').then((module) => ({
    default: module.DevicesPage,
  })),
)
const DeviceDetailPage = lazy(() =>
  import('./pages/DeviceDetailPage').then((module) => ({
    default: module.DeviceDetailPage,
  })),
)
const LiveReadingsPage = lazy(() =>
  import('./pages/LiveReadingsPage').then((module) => ({
    default: module.LiveReadingsPage,
  })),
)
const EnergyHistoryPage = lazy(() =>
  import('./pages/EnergyHistoryPage').then((module) => ({
    default: module.EnergyHistoryPage,
  })),
)
const CalibrationProfilesPage = lazy(() =>
  import('./pages/CalibrationProfilesPage').then((module) => ({
    default: module.CalibrationProfilesPage,
  })),
)
const AuditLogPage = lazy(() =>
  import('./pages/AuditLogPage').then((module) => ({
    default: module.AuditLogPage,
  })),
)
const ValidationReportsPage = lazy(() =>
  import('./pages/ValidationReportsPage').then((module) => ({
    default: module.ValidationReportsPage,
  })),
)
const DashboardPage = lazy(() =>
  import('./pages/DashboardPage').then((module) => ({
    default: module.DashboardPage,
  })),
)
const CircuitDetailPage = lazy(() =>
  import('./pages/CircuitDetailPage').then((module) => ({
    default: module.CircuitDetailPage,
  })),
)

export function App() {
  return (
    <BrowserRouter>
      <Suspense
        fallback={
          <main className="loading-screen">
            <h1>Loading meter operations</h1>
          </main>
        }
      >
        <Routes>
          <Route path="/" element={<MeterOverviewPage />} />
          <Route path="/devices" element={<DevicesPage />} />
          <Route path="/devices/:deviceId" element={<DeviceDetailPage />} />
          <Route path="/live" element={<LiveReadingsPage />} />
          <Route path="/energy-history" element={<EnergyHistoryPage />} />
          <Route path="/calibrations" element={<CalibrationProfilesPage />} />
          <Route path="/audit" element={<AuditLogPage />} />
          <Route path="/validation" element={<ValidationReportsPage />} />
          <Route path="/simulation" element={<DashboardPage />} />
          <Route path="/circuits/:circuitId" element={<CircuitDetailPage />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
