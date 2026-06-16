import { useMemo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { MeterReading } from '../types'

interface MetrologyChartsProps {
  readings: MeterReading[]
  title?: string
}

const chartDefinitions = [
  {
    key: 'active_power_w',
    title: 'Active power',
    unit: 'W',
    color: '#21d4d9',
  },
  {
    key: 'current_rms',
    title: 'RMS current',
    unit: 'A',
    color: '#6cbaff',
  },
  {
    key: 'power_factor',
    title: 'Power factor',
    unit: '',
    color: '#ae9fff',
  },
  {
    key: 'import_energy_wh',
    title: 'Cumulative import energy',
    unit: 'Wh',
    color: '#71e59e',
  },
  {
    key: 'interval_import_energy_wh',
    title: 'Interval energy',
    unit: 'Wh',
    color: '#ffc45c',
  },
] as const

const tooltipStyle = {
  color: '#eef7fb',
  background: '#101d2d',
  border: '1px solid #2b4056',
  borderRadius: 12,
  boxShadow: '0 16px 36px rgba(0, 6, 16, 0.4)',
}

export function MetrologyCharts({
  readings,
  title = 'Meter history',
}: MetrologyChartsProps) {
  const points = useMemo(
    () =>
      [...readings]
        .reverse()
        .slice(-80)
        .map((reading) => ({
          ...reading,
          label: new Date(reading.timestamp).toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
          }),
        })),
    [readings],
  )

  if (!points.length) {
    return (
      <section className="panel history-placeholder">
        No calibrated meter readings are available yet.
      </section>
    )
  }

  return (
    <section className="history-section">
      <div className="section-heading">
        <div>
          <p className="eyebrow">Persisted calibrated results</p>
          <h2>{title}</h2>
        </div>
        <span className="table-caption">Latest {points.length} samples</span>
      </div>
      <div className="meter-chart-grid">
        {chartDefinitions.map((definition, index) => (
          <article
            className={`panel history-chart ${
              index === 0 ? 'history-chart--wide' : ''
            }`}
            key={definition.key}
          >
            <div className="history-chart-heading">
              <div>
                <small>{definition.unit || 'ratio'}</small>
                <h3>{definition.title} over time</h3>
              </div>
            </div>
            <div className="history-chart-body">
              <ResponsiveContainer
                width="100%"
                height="100%"
                minWidth={0}
                initialDimension={{ width: 600, height: 230 }}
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
                    minTickGap={24}
                    tick={{ fill: '#71899d', fontSize: 10 }}
                  />
                  <YAxis
                    axisLine={false}
                    tickLine={false}
                    domain={
                      definition.key === 'power_factor'
                        ? [0.7, 1]
                        : ['auto', 'auto']
                    }
                    tick={{ fill: '#71899d', fontSize: 10 }}
                    tickFormatter={(value) =>
                      Number(value).toLocaleString(undefined, {
                        maximumFractionDigits: 2,
                      })
                    }
                  />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelStyle={{ color: '#8da3b3' }}
                    formatter={(value) => [
                      `${Number(value).toLocaleString(undefined, {
                        maximumFractionDigits: 4,
                      })}${definition.unit ? ` ${definition.unit}` : ''}`,
                      definition.title,
                    ]}
                  />
                  <Line
                    type="monotone"
                    dataKey={definition.key}
                    stroke={definition.color}
                    strokeWidth={2.5}
                    dot={false}
                    animationDuration={350}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </article>
        ))}
      </div>
    </section>
  )
}
