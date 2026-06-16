import { useState, type FormEvent } from 'react'
import { Settings, X } from 'lucide-react'

import type { UserSettings } from '../types'

interface SettingsFormProps {
  settings: UserSettings
  onClose: () => void
  onSave: (settings: UserSettings) => Promise<void>
}

export function SettingsForm({
  settings,
  onClose,
  onSave,
}: SettingsFormProps) {
  const [form, setForm] = useState(settings)
  const [isSaving, setIsSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  function update(field: keyof UserSettings, value: string) {
    setForm((current) => ({
      ...current,
      [field]: Number(value),
    }))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      await onSave(form)
      onClose()
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to save settings.',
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
        aria-labelledby="settings-title"
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <div className="modal-title">
            <span>
              <Settings size={20} aria-hidden="true" />
            </span>
            <div>
              <p className="eyebrow">Persistent preferences</p>
              <h2 id="settings-title">Monitor settings</h2>
            </div>
          </div>
          <button
            className="icon-button"
            type="button"
            aria-label="Close settings"
            onClick={onClose}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <label className="form-field">
              <span>Default electricity rate ($/kWh)</span>
              <input
                type="number"
                min="0"
                max="10"
                step="0.01"
                value={form.default_cost_per_kwh}
                onChange={(event) =>
                  update('default_cost_per_kwh', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Default current threshold (A)</span>
              <input
                type="number"
                min="0.1"
                max="500"
                step="0.1"
                value={form.default_current_threshold}
                onChange={(event) =>
                  update('default_current_threshold', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Default power threshold (W)</span>
              <input
                type="number"
                min="1"
                max="500000"
                step="1"
                value={form.default_power_threshold_w}
                onChange={(event) =>
                  update('default_power_threshold_w', event.target.value)
                }
              />
            </label>
            <label className="form-field">
              <span>Default low PF threshold</span>
              <input
                type="number"
                min="0.1"
                max="1"
                step="0.01"
                value={form.default_power_factor_threshold}
                onChange={(event) =>
                  update('default_power_factor_threshold', event.target.value)
                }
              />
            </label>
            <label className="form-field form-field--wide">
              <span>Bad readings required before a warning</span>
              <input
                type="number"
                min="1"
                max="20"
                step="1"
                value={form.warning_consecutive_readings}
                onChange={(event) =>
                  update('warning_consecutive_readings', event.target.value)
                }
              />
            </label>
          </div>

          <div className="formula-note">
            Settings and warning behavior are stored in SQLite and survive
            backend restarts.
          </div>
          {error && <p className="form-error">{error}</p>}
          <div className="modal-actions">
            <button
              className="button button--secondary"
              type="button"
              onClick={onClose}
            >
              Cancel
            </button>
            <button
              className="button button--primary"
              type="submit"
              disabled={isSaving}
            >
              {isSaving ? 'Saving...' : 'Save settings'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
