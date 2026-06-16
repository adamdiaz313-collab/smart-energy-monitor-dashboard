import { AlertTriangle, Pencil, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

import type { Circuit, Reading } from '../types'

interface CircuitTableProps {
  readings: Reading[]
  circuits: Circuit[]
  onEdit: (circuit: Circuit) => void
}

function formatNumber(value: number, digits = 1) {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

export function CircuitTable({
  readings,
  circuits,
  onEdit,
}: CircuitTableProps) {
  const circuitsById = new Map(circuits.map((circuit) => [circuit.id, circuit]))

  return (
    <section className="panel table-panel">
      <div className="panel-heading table-heading">
        <div>
          <p className="eyebrow">Circuit detail</p>
          <h2>Current readings</h2>
        </div>
        <p className="table-caption">{readings.length} monitored circuits</p>
      </div>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Circuit</th>
              <th scope="col">Voltage</th>
              <th scope="col">Current</th>
              <th scope="col">Real power</th>
              <th scope="col">Apparent</th>
              <th scope="col">PF</th>
              <th scope="col">Energy</th>
              <th scope="col">Status</th>
              <th scope="col">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {readings.map((reading) => {
              const hasWarning =
                reading.overload_warning || reading.low_power_factor_warning
              const circuit = circuitsById.get(reading.circuit_id)

              return (
                <tr key={reading.circuit_id}>
                  <td>
                    <div className="circuit-name">
                      <span className="circuit-marker" />
                      <div>
                        <Link
                          className="circuit-link"
                          to={`/circuits/${reading.circuit_id}`}
                        >
                          {reading.load_name}
                        </Link>
                        <small>
                          {new Date(reading.timestamp).toLocaleTimeString()}
                        </small>
                      </div>
                    </div>
                  </td>
                  <td>{formatNumber(reading.voltage)} V</td>
                  <td>{formatNumber(reading.current, 2)} A</td>
                  <td className="power-cell">
                    {formatNumber(reading.real_power_w, 0)} W
                  </td>
                  <td>{formatNumber(reading.apparent_power_va, 0)} VA</td>
                  <td>
                    <span
                      className={
                        reading.low_power_factor_warning ? 'pf-low' : undefined
                      }
                    >
                      {reading.power_factor.toFixed(2)}
                    </span>
                  </td>
                  <td>{reading.energy_kwh.toFixed(3)} kWh</td>
                  <td>
                    <div className="status-badges">
                      {reading.overload_warning && (
                        <span className="badge badge--danger">
                          <AlertTriangle size={12} aria-hidden="true" />
                          {reading.current_warning && reading.power_warning
                            ? 'Current + power'
                            : reading.current_warning
                              ? 'High current'
                              : 'High power'}
                        </span>
                      )}
                      {reading.low_power_factor_warning && (
                        <span className="badge badge--warning">
                          <AlertTriangle size={12} aria-hidden="true" />
                          Low PF
                        </span>
                      )}
                      {!hasWarning && (
                        <span className="badge badge--normal">
                          <ShieldCheck size={12} aria-hidden="true" />
                          Normal
                        </span>
                      )}
                    </div>
                  </td>
                  <td>
                    <button
                      className="icon-button"
                      type="button"
                      aria-label={`Edit ${reading.load_name}`}
                      onClick={() => circuit && onEdit(circuit)}
                      disabled={!circuit}
                    >
                      <Pencil size={15} aria-hidden="true" />
                    </button>
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
