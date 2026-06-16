import { useState, type FormEvent } from 'react'
import { Gauge, X } from 'lucide-react'

import type { Circuit, CircuitInput, UserSettings } from '../types'

interface CircuitFormProps {
  circuit: Circuit | null
  defaults?: UserSettings | null
  onClose: () => void
  onSave: (input: CircuitInput, circuitId?: string) => Promise<void>
}

const DEFAULT_INPUT: CircuitInput = {
  name: '',
  nominal_voltage: 120,
  base_current: 5,
  power_factor: 0.95,
  current_threshold: 15,
  power_threshold_w: 1800,
  power_factor_threshold: 0.85,
  cost_per_kwh: 0.18,
}

export function CircuitForm({
  circuit,
  defaults,
  onClose,
  onSave,
}: CircuitFormProps) {
  const [form, setForm] = useState<CircuitInput>(
    circuit
      ? {
          name: circuit.name,
          nominal_voltage: circuit.nominal_voltage,
          base_current: circuit.base_current,
          power_factor: circuit.power_factor,
          current_threshold: circuit.current_threshold,
          power_threshold_w: circuit.power_threshold_w,
          power_factor_threshold: circuit.power_factor_threshold,
          cost_per_kwh: circuit.cost_per_kwh,
        }
      : defaults
        ? {
            ...DEFAULT_INPUT,
            current_threshold: defaults.default_current_threshold,
            power_threshold_w: defaults.default_power_threshold_w,
            power_factor_threshold:
              defaults.default_power_factor_threshold,
            cost_per_kwh: defaults.default_cost_per_kwh,
          }
        : DEFAULT_INPUT,
  )
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function updateNumber(field: keyof CircuitInput, value: string) {
    setForm((current) => ({ ...current, [field]: Number(value) }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSaving(true)
    setError(null)

    try {
      await onSave(form, circuit?.id)
      onClose()
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to save circuit.',
      )
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={onClose}>
      <section
        className="modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="circuit-form-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div className="modal-title">
            <span>
              <Gauge size={20} aria-hidden="true" />
            </span>
            <div>
              <p className="eyebrow">{circuit ? 'Configuration' : 'New monitor'}</p>
              <h2 id="circuit-form-title">
                {circuit ? 'Edit circuit' : 'Add a circuit'}
              </h2>
            </div>
          </div>
          <button
            className="icon-button"
            type="button"
            aria-label="Close circuit form"
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <label className="form-field form-field--wide">
            <span>Circuit or load name</span>
            <input
              required
              value={form.name}
              placeholder="Example: EV Charger"
              onChange={(event) =>
                setForm((current) => ({
                  ...current,
                  name: event.target.value,
                }))
              }
            />
          </label>

          <div className="form-grid">
            <label className="form-field">
              <span>Nominal voltage (V)</span>
              <input
                required
                type="number"
                min="1"
                max="600"
                step="0.1"
                value={form.nominal_voltage}
                onChange={(event) =>
                  updateNumber('nominal_voltage', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Typical current (A)</span>
              <input
                required
                type="number"
                min="0"
                max="500"
                step="0.1"
                value={form.base_current}
                onChange={(event) =>
                  updateNumber('base_current', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Power factor</span>
              <input
                required
                type="number"
                min="0.1"
                max="1"
                step="0.01"
                value={form.power_factor}
                onChange={(event) =>
                  updateNumber('power_factor', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Current warning threshold (A)</span>
              <input
                required
                type="number"
                min="0.1"
                max="500"
                step="0.1"
                value={form.current_threshold}
                onChange={(event) =>
                  updateNumber('current_threshold', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Power warning threshold (W)</span>
              <input
                required
                type="number"
                min="1"
                max="500000"
                step="1"
                value={form.power_threshold_w}
                onChange={(event) =>
                  updateNumber('power_threshold_w', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Low power factor threshold</span>
              <input
                required
                type="number"
                min="0.1"
                max="1"
                step="0.01"
                value={form.power_factor_threshold}
                onChange={(event) =>
                  updateNumber('power_factor_threshold', event.target.value)
                }
              />
            </label>
            <label className="form-field form-field--wide">
              <span>Electricity rate ($/kWh)</span>
              <input
                required
                type="number"
                min="0"
                max="10"
                step="0.01"
                value={form.cost_per_kwh}
                onChange={(event) =>
                  updateNumber('cost_per_kwh', event.target.value)
                }
              />
            </label>
          </div>

          <div className="formula-note">
            Real power is calculated from the simulated RMS values using
            <strong> P = V x I x PF</strong>.
          </div>

          {error && <p className="form-error">{error}</p>}

          <div className="modal-actions">
            <button className="button button--secondary" type="button" onClick={onClose}>
              Cancel
            </button>
            <button className="button button--primary" type="submit" disabled={isSaving}>
              {isSaving ? 'Saving...' : circuit ? 'Save changes' : 'Add circuit'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
