import { useEffect, useState } from 'react'
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { energyApi } from '../api'
import type { HistoryPeriod, HistoryPoint } from '../types'

interface HistoricalChartsProps {
  circuitId?: string
  title?: string
}

const PERIODS: Array<{ value: HistoryPeriod; label: string }> = [
  { value: 'daily', label: '24 hours' },
  { value: 'weekly', label: '7 days' },
  { value: 'monthly', label: '30 days' },
]

const tooltipStyle = {
  color: '#eef7fb',
  background: '#101d2d',
  border: '1px solid #2b4056',
  borderRadius: 12,
  boxShadow: '0 16px 36px rgba(0, 6, 16, 0.4)',
}

function powerLabel(value: number) {
  return value >= 1_000
    ? `${(value / 1_000).toFixed(1)}k`
    : `${value.toFixed(0)}`
}

export function HistoricalCharts({
  circuitId,
  title = 'Historical performance',
}: HistoricalChartsProps) {
  const [period, setPeriod] = useState<HistoryPeriod>('daily')
  const [points, setPoints] = useState<HistoryPoint[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let mounted = true
    energyApi
      .getHistory(period, circuitId)
      .then((response) => {
        if (mounted) {
          setPoints(response.points)
          setError(null)
        }
      })
      .catch((caughtError: unknown) => {
        if (mounted) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load historical data.',
          )
        }
      })
      .finally(() => {
        if (mounted) setIsLoading(false)
      })
    return () => {
      mounted = false
    }
  }, [circuitId, period])

  return (
    <section className="history-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">Persistent history</p>
          <h2>{title}</h2>
        </div>
        <div className="period-tabs" aria-label="Historical time range">
          {PERIODS.map((option) => (
            <button
              className={period === option.value ? 'is-active' : ''}
              key={option.value}
              type="button"
              onClick={() => {
                setIsLoading(true)
                setPeriod(option.value)
              }}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {isLoading && (
        <div className="panel history-placeholder">Loading historical data...</div>
      )}
      {error && <div className="error-banner">{error}</div>}
      {!isLoading && !error && points.length === 0 && (
        <div className="panel history-placeholder">
          No readings are available for this time range.
        </div>
      )}

      {!isLoading && !error && points.length > 0 && (
        <div className="history-grid">
          <article className="panel history-chart history-chart--wide">
            <div className="history-chart-heading">
              <div>
                <small>Consumption and spend</small>
                <h3>Energy and cost over time</h3>
              </div>
              <div className="dual-legend">
                <span className="legend-energy">Energy</span>
                <span className="legend-cost">Cost</span>
              </div>
            </div>
            <div className="history-chart-body">
              <ResponsiveContainer
                width="100%"
                height="100%"
                minWidth={0}
                initialDimension={{ width: 800, height: 240 }}
              >
                <ComposedChart data={points}>
                  <CartesianGrid
                    stroke="#223348"
                    strokeDasharray="4 4"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    minTickGap={24}
                  />
                  <YAxis
                    yAxisId="energy"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                  />
                  <YAxis
                    yAxisId="cost"
                    orientation="right"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    tickFormatter={(value) => `$${Number(value).toFixed(1)}`}
                  />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelStyle={{ color: '#8da3b3' }}
                    formatter={(value, name) => [
                      name === 'Cost'
                        ? `$${Number(value).toFixed(2)}`
                        : `${Number(value).toFixed(3)} kWh`,
                      name,
                    ]}
                  />
                  <Bar
                    yAxisId="energy"
                    dataKey="energy_kwh"
                    name="Energy"
                    fill="#21d4d9"
                    fillOpacity={0.58}
                    radius={[5, 5, 0, 0]}
                  />
                  <Line
                    yAxisId="cost"
                    type="monotone"
                    dataKey="cost"
                    name="Cost"
                    stroke="#ff91b5"
                    strokeWidth={2.5}
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
          </article>

          <article className="panel history-chart">
            <div className="history-chart-heading">
              <div>
                <small>Demand profile</small>
                <h3>Average and peak power</h3>
              </div>
            </div>
            <div className="history-chart-body">
              <ResponsiveContainer
                width="100%"
                height="100%"
                minWidth={0}
                initialDimension={{ width: 500, height: 220 }}
              >
                <LineChart data={points}>
                  <CartesianGrid
                    stroke="#223348"
                    strokeDasharray="4 4"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    minTickGap={24}
                  />
                  <YAxis
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    tickFormatter={powerLabel}
                  />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelStyle={{ color: '#8da3b3' }}
                    formatter={(value, name) => [
                      `${Number(value).toFixed(0)} W`,
                      name,
                    ]}
                  />
                  <Line
                    type="monotone"
                    dataKey="average_power_w"
                    name="Average power"
                    stroke="#21d4d9"
                    strokeWidth={2.5}
                    dot={false}
                  />
                  <Line
                    type="monotone"
                    dataKey="peak_power_w"
                    name="Peak power"
                    stroke="#ffc45c"
                    strokeWidth={2}
                    strokeDasharray="5 5"
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </article>

          <article className="panel history-chart">
            <div className="history-chart-heading">
              <div>
                <small>Electrical quality</small>
                <h3>Power factor and current</h3>
              </div>
            </div>
            <div className="history-chart-body">
              <ResponsiveContainer
                width="100%"
                height="100%"
                minWidth={0}
                initialDimension={{ width: 500, height: 220 }}
              >
                <LineChart data={points}>
                  <CartesianGrid
                    stroke="#223348"
                    strokeDasharray="4 4"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="label"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    minTickGap={24}
                  />
                  <YAxis
                    yAxisId="pf"
                    domain={[0, 1]}
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                  />
                  <YAxis
                    yAxisId="current"
                    orientation="right"
                    axisLine={false}
                    tickLine={false}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                  />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelStyle={{ color: '#8da3b3' }}
                    formatter={(value, name) => [
                      name === 'Current'
                        ? `${Number(value).toFixed(2)} A`
                        : Number(value).toFixed(3),
                      name,
                    ]}
                  />
                  <Line
                    yAxisId="pf"
                    type="monotone"
                    dataKey="average_power_factor"
                    name="Power factor"
                    stroke="#ae9fff"
                    strokeWidth={2.5}
                    dot={false}
                  />
                  <Line
                    yAxisId="current"
                    type="monotone"
                    dataKey="average_current"
                    name="Current"
                    stroke="#6cbaff"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </article>
        </div>
      )}
    </section>
  )
}
