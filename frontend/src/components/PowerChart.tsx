import { useMemo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import type { Reading } from '../types'

interface PowerChartProps {
  readings: Reading[]
  peakPower: number
}

interface ChartPoint {
  timestamp: number
  time: string
  power: number
}

function wattsLabel(value: number) {
  return value >= 1_000 ? `${(value / 1_000).toFixed(1)}k` : `${value.toFixed(0)}`
}

export function PowerChart({ readings, peakPower }: PowerChartProps) {
  const chartData = useMemo<ChartPoint[]>(() => {
    const points = new Map<string, number>()

    readings.forEach((reading) => {
      points.set(
        reading.timestamp,
        (points.get(reading.timestamp) ?? 0) + reading.real_power_w,
      )
    })

    return [...points.entries()]
      .map(([timestamp, power]) => ({
        timestamp: new Date(timestamp).getTime(),
        time: new Date(timestamp).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }),
        power,
      }))
      .sort((a, b) => a.timestamp - b.timestamp)
      .slice(-24)
  }, [readings])

  return (
    <section className="panel chart-panel">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">Live demand</p>
          <h2>Power over time</h2>
        </div>
        <div className="chart-legend">
          <span className="legend-dot" />
          Total real power
        </div>
      </div>

      <div className="chart-wrap" aria-label="Real power line chart">
        <ResponsiveContainer
          width="100%"
          height="100%"
          minWidth={0}
          initialDimension={{ width: 900, height: 260 }}
        >
          <LineChart data={chartData} margin={{ top: 12, right: 8, left: -18, bottom: 0 }}>
            <CartesianGrid stroke="#223348" strokeDasharray="4 4" vertical={false} />
            <XAxis
              dataKey="time"
              axisLine={false}
              tickLine={false}
              tick={{ fill: '#71899d', fontSize: 11 }}
              minTickGap={28}
            />
            <YAxis
              axisLine={false}
              tickLine={false}
              tick={{ fill: '#71899d', fontSize: 11 }}
              tickFormatter={wattsLabel}
            />
            <Tooltip
              cursor={{ stroke: '#3bd9d5', strokeDasharray: '4 4' }}
              contentStyle={{
                color: '#eef7fb',
                background: '#101d2d',
                border: '1px solid #2b4056',
                borderRadius: 12,
                boxShadow: '0 16px 36px rgba(0, 6, 16, 0.4)',
              }}
              labelStyle={{ color: '#8da3b3' }}
              formatter={(value) => [
                `${Number(value).toLocaleString(undefined, {
                  maximumFractionDigits: 0,
                })} W`,
                'Real power',
              ]}
            />
            <ReferenceLine
              y={peakPower}
              stroke="#ffc45c"
              strokeDasharray="5 5"
              ifOverflow="extendDomain"
            />
            <Line
              type="monotone"
              dataKey="power"
              stroke="#21d4d9"
              strokeWidth={3}
              dot={false}
              activeDot={{ r: 5, fill: '#21d4d9', stroke: '#081322', strokeWidth: 3 }}
              animationDuration={450}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
