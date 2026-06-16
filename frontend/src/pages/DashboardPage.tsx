import { lazy, Suspense, useMemo, useState } from 'react'
import {
  Activity,
  Ampersand,
  BatteryCharging,
  Bolt,
  CircleDollarSign,
  Download,
  Gauge,
  Plus,
  RefreshCw,
  Settings,
  Waves,
  Zap,
} from 'lucide-react'

import { API_BASE_URL } from '../api'
import { AnalyticsPanel } from '../components/AnalyticsPanel'
import { AppHeader } from '../components/AppHeader'
import { CircuitForm } from '../components/CircuitForm'
import { CircuitTable } from '../components/CircuitTable'
import { DemandPanel } from '../components/DemandPanel'
import { MetricCard } from '../components/MetricCard'
import { SettingsForm } from '../components/SettingsForm'
import { SimulationControls } from '../components/SimulationControls'
import { WarningCenter } from '../components/WarningCenter'
import { useDashboard } from '../hooks/useDashboard'
import type { Circuit } from '../types'

const PowerChart = lazy(() =>
  import('../components/PowerChart').then((module) => ({
    default: module.PowerChart,
  })),
)
const HistoricalCharts = lazy(() =>
  import('../components/HistoricalCharts').then((module) => ({
    default: module.HistoricalCharts,
  })),
)

function formatPower(value: number) {
  return value >= 1_000
    ? `${(value / 1_000).toFixed(2)} kW`
    : `${value.toFixed(0)} W`
}

export function DashboardPage() {
  const {
    summary,
    readings,
    circuits,
    analytics,
    simulation,
    settings,
    warnings,
    isLoading,
    isWorking,
    error,
    lastUpdated,
    generateReading,
    pauseSimulation,
    resumeSimulation,
    resetSimulation,
    configureSimulation,
    acknowledgeWarning,
    saveCircuit,
    saveSettings,
  } = useDashboard()
  const [formOpen, setFormOpen] = useState(false)
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [editingCircuit, setEditingCircuit] = useState<Circuit | null>(null)

  const latestReadings = useMemo(() => {
    const latestByCircuit = new Map<string, (typeof readings)[number]>()
    readings.forEach((reading) => {
      if (!latestByCircuit.has(reading.circuit_id)) {
        latestByCircuit.set(reading.circuit_id, reading)
      }
    })
    return [...latestByCircuit.values()]
  }, [readings])

  const openWarnings = useMemo(
    () => warnings.filter((warning) => warning.state !== 'resolved'),
    [warnings],
  )

  function openNewCircuit() {
    setEditingCircuit(null)
    setFormOpen(true)
  }

  function openEditCircuit(circuit: Circuit) {
    setEditingCircuit(circuit)
    setFormOpen(true)
  }

  function handleReset() {
    if (
      window.confirm(
        'Reset all accumulated readings, energy totals, and warning history?',
      )
    ) {
      resetSimulation()
    }
  }

  if (isLoading && !summary) {
    return (
      <main className="loading-screen">
        <div className="brand-mark">
          <Zap size={24} aria-hidden="true" />
        </div>
        <h1>Smart Energy Monitor</h1>
        <p>Loading persisted circuits and historical readings...</p>
      </main>
    )
  }

  if (!summary || !simulation || !analytics) {
    return (
      <main className="loading-screen">
        <div className="brand-mark brand-mark--error">
          <Bolt size={24} aria-hidden="true" />
        </div>
        <h1>Dashboard unavailable</h1>
        <p>{error ?? 'Start the FastAPI backend and try again.'}</p>
      </main>
    )
  }

  return (
    <div className="app-shell">
      <AppHeader simulation={simulation} lastUpdated={lastUpdated} />

      <main className="dashboard">
        <section className="dashboard-title">
          <div>
            <p className="eyebrow">Facility overview</p>
            <h1>Energy command center</h1>
            <p>
              Persistent demand, cost, power quality, and warning intelligence.
            </p>
          </div>
          <div className="dashboard-actions">
            <button
              className="button button--secondary"
              type="button"
              onClick={generateReading}
              disabled={isWorking}
            >
              <RefreshCw
                size={16}
                className={isWorking ? 'spin' : undefined}
                aria-hidden="true"
              />
              Generate reading
            </button>
            <button
              className="button button--secondary"
              type="button"
              onClick={() => setSettingsOpen(true)}
              disabled={!settings}
            >
              <Settings size={16} aria-hidden="true" />
              Settings
            </button>
            <a
              className="button button--secondary"
              href={`${API_BASE_URL}/api/readings/export`}
            >
              <Download size={16} aria-hidden="true" />
              Export CSV
            </a>
            <button
              className="button button--primary"
              type="button"
              onClick={openNewCircuit}
            >
              <Plus size={17} aria-hidden="true" />
              Add circuit
            </button>
          </div>
        </section>

        {error && (
          <div className="error-banner" role="alert">
            <Bolt size={17} aria-hidden="true" />
            {error}
          </div>
        )}

        <SimulationControls
          simulation={simulation}
          isWorking={isWorking}
          onPause={pauseSimulation}
          onResume={resumeSimulation}
          onReset={handleReset}
          onConfigure={configureSimulation}
        />

        <section className="metrics-grid" aria-label="Energy summary metrics">
          <MetricCard
            label="Average voltage"
            value={`${summary.average_voltage.toFixed(1)} V`}
            detail={`${summary.active_circuits} persisted circuits`}
            icon={Waves}
            accent="teal"
          />
          <MetricCard
            label="Total current"
            value={`${summary.total_current.toFixed(2)} A`}
            detail="Across latest readings"
            icon={Ampersand}
            accent="blue"
          />
          <MetricCard
            label="Real power"
            value={formatPower(summary.total_real_power_w)}
            detail={`${formatPower(summary.total_apparent_power_va)} apparent`}
            icon={Activity}
            accent="purple"
          />
          <MetricCard
            label="Power factor"
            value={summary.average_power_factor.toFixed(2)}
            detail={
              summary.average_power_factor < 0.85
                ? 'Correction advised'
                : 'Healthy system ratio'
            }
            icon={Gauge}
            accent="amber"
          />
          <MetricCard
            label="Energy use"
            value={`${summary.total_energy_kwh.toFixed(2)} kWh`}
            detail="Persisted cumulative use"
            icon={BatteryCharging}
            accent="green"
          />
          <MetricCard
            label="Estimated cost"
            value={`$${summary.total_estimated_cost.toFixed(2)}`}
            detail="Based on circuit rates"
            icon={CircleDollarSign}
            accent="rose"
          />
        </section>

        <div className="analytics-grid">
          <Suspense
            fallback={
              <section className="panel chart-loading">
                Loading demand chart...
              </section>
            }
          >
            <PowerChart
              readings={readings}
              peakPower={summary.peak_power_demand_w}
            />
          </Suspense>
          <DemandPanel summary={summary} />
        </div>

        <AnalyticsPanel analytics={analytics} />

        <Suspense
          fallback={
            <section className="panel history-placeholder">
              Loading historical charts...
            </section>
          }
        >
          <HistoricalCharts />
        </Suspense>

        <div className="operations-grid">
          <CircuitTable
            readings={latestReadings}
            circuits={circuits}
            onEdit={openEditCircuit}
          />
          <WarningCenter
            warnings={openWarnings}
            onAcknowledge={acknowledgeWarning}
            compact
          />
        </div>
      </main>

      <footer>
        <span>Smart Energy Monitor</span>
        <span>SQLite persistence + FastAPI + React</span>
      </footer>

      {formOpen && (
        <CircuitForm
          key={editingCircuit?.id ?? 'new'}
          circuit={editingCircuit}
          defaults={settings}
          onClose={() => setFormOpen(false)}
          onSave={saveCircuit}
        />
      )}
      {settingsOpen && settings && (
        <SettingsForm
          settings={settings}
          onClose={() => setSettingsOpen(false)}
          onSave={saveSettings}
        />
      )}
    </div>
  )
}
