import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import {
  Activity,
  ArrowLeft,
  BatteryCharging,
  CircleDollarSign,
  Gauge,
  Waves,
  Zap,
} from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import { energyApi } from '../api'
import { AppHeader } from '../components/AppHeader'
import { MetricCard } from '../components/MetricCard'
import { WarningCenter } from '../components/WarningCenter'
import type {
  CircuitDetail,
  Reading,
  SimulationStatus,
} from '../types'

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

export function CircuitDetailPage() {
  const { circuitId } = useParams()
  const [detail, setDetail] = useState<CircuitDetail | null>(null)
  const [readings, setReadings] = useState<Reading[]>([])
  const [simulation, setSimulation] = useState<SimulationStatus | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    if (!circuitId) return
    const [nextDetail, nextReadings, nextSimulation] = await Promise.all([
      energyApi.getCircuitDetail(circuitId),
      energyApi.listReadings(circuitId, 160),
      energyApi.getSimulationStatus(),
    ])
    setDetail(nextDetail)
    setReadings(nextReadings)
    setSimulation(nextSimulation)
    setLastUpdated(new Date())
    setError(null)
  }, [circuitId])

  useEffect(() => {
    let mounted = true
    const initialTimer = window.setTimeout(() => {
      refresh().catch((caughtError: unknown) => {
        if (mounted) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load circuit details.',
          )
        }
      })
    }, 0)
    const timer = window.setInterval(async () => {
      try {
        await energyApi.tickSimulation()
        if (mounted) await refresh()
      } catch {
        // The visible error state is updated by the next explicit refresh.
      }
    }, 3_000)
    return () => {
      mounted = false
      window.clearTimeout(initialTimer)
      window.clearInterval(timer)
    }
  }, [refresh])

  async function acknowledgeWarning(id: string) {
    await energyApi.acknowledgeWarning(id)
    await refresh()
  }

  if (error) {
    return (
      <main className="loading-screen">
        <h1>Circuit unavailable</h1>
        <p>{error}</p>
        <Link className="button button--primary" to="/">
          Return to dashboard
        </Link>
      </main>
    )
  }

  if (!detail) {
    return (
      <main className="loading-screen">
        <div className="brand-mark">
          <Zap size={24} aria-hidden="true" />
        </div>
        <h1>Loading circuit intelligence</h1>
      </main>
    )
  }

  const reading = detail.latest_reading
  const openWarnings = detail.warnings.filter(
    (warning) => warning.state !== 'resolved',
  )

  return (
    <div className="app-shell">
      <AppHeader simulation={simulation} lastUpdated={lastUpdated} />
      <main className="dashboard circuit-detail-page">
        <Link className="back-link" to="/">
          <ArrowLeft size={15} aria-hidden="true" />
          Back to facility overview
        </Link>

        <section className="circuit-detail-hero">
          <div>
            <p className="eyebrow">Circuit intelligence</p>
            <h1>{detail.circuit.name}</h1>
            <p>
              Live measurements, persisted energy totals, thresholds, and event
              history for this circuit.
            </p>
          </div>
          <div className="threshold-summary">
            <span>{detail.circuit.current_threshold.toFixed(1)} A limit</span>
            <span>{formatPower(detail.circuit.power_threshold_w)} limit</span>
            <span>PF {detail.circuit.power_factor_threshold.toFixed(2)} min</span>
          </div>
        </section>

        <section className="detail-metrics metrics-grid">
          <MetricCard
            label="Voltage"
            value={`${reading?.voltage.toFixed(1) ?? '0.0'} V`}
            detail="Latest RMS measurement"
            icon={Waves}
            accent="teal"
          />
          <MetricCard
            label="Current"
            value={`${reading?.current.toFixed(2) ?? '0.00'} A`}
            detail="Latest load current"
            icon={Activity}
            accent="blue"
          />
          <MetricCard
            label="Real power"
            value={formatPower(reading?.real_power_w ?? 0)}
            detail={`${(reading?.apparent_power_va ?? 0).toFixed(0)} VA apparent`}
            icon={Zap}
            accent="purple"
          />
          <MetricCard
            label="Power factor"
            value={(reading?.power_factor ?? 0).toFixed(2)}
            detail="Real to apparent power"
            icon={Gauge}
            accent="amber"
          />
          <MetricCard
            label="Energy"
            value={`${detail.total_energy_kwh.toFixed(2)} kWh`}
            detail="Persisted cumulative use"
            icon={BatteryCharging}
            accent="green"
          />
          <MetricCard
            label="Cost"
            value={`$${detail.total_cost.toFixed(2)}`}
            detail={`$${detail.circuit.cost_per_kwh.toFixed(2)} per kWh`}
            icon={CircleDollarSign}
            accent="rose"
          />
        </section>

        <div className="detail-stat-strip">
          <article>
            <small>Average demand</small>
            <strong>{formatPower(detail.average_power_w)}</strong>
          </article>
          <article>
            <small>Peak demand</small>
            <strong>{formatPower(detail.peak_power_w)}</strong>
          </article>
          <article>
            <small>Reading source</small>
            <strong>{reading?.source === 'sensor' ? 'ESP32 / sensor' : 'Simulation'}</strong>
          </article>
          <article>
            <small>Open warnings</small>
            <strong>{openWarnings.length}</strong>
          </article>
        </div>

        <div className="detail-live-grid">
          <Suspense
            fallback={
              <section className="panel chart-loading">
                Loading circuit demand...
              </section>
            }
          >
            <PowerChart readings={readings} peakPower={detail.peak_power_w} />
          </Suspense>
          <WarningCenter
            warnings={detail.warnings}
            onAcknowledge={acknowledgeWarning}
            compact
          />
        </div>

        <Suspense
          fallback={
            <section className="panel history-placeholder">
              Loading circuit history...
            </section>
          }
        >
          <HistoricalCharts
            circuitId={detail.circuit.id}
            title={`${detail.circuit.name} history`}
          />
        </Suspense>
      </main>
    </div>
  )
}
