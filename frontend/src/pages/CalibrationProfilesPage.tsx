import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { BadgeCheck, Plus, RotateCcw } from 'lucide-react'

import { energyApi } from '../api'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'
import type {
  CalibrationProfile,
  CalibrationProfileInput,
} from '../types'

function initialProfile(deviceId = ''): CalibrationProfileInput {
  return {
    calibration_id: '',
    device_id: deviceId,
    calibration_date: new Date().toISOString(),
    voltage_gain_correction: 1,
    current_gain_correction: 1,
    phase_correction_degrees: 0,
    power_gain_correction: 1,
    temperature_compensation_notes: '',
    reference_instrument_notes: '',
    operator_notes: '',
    active_or_retired_status: 'active',
  }
}

export function CalibrationProfilesPage() {
  const { summary, devices, lastUpdated } = useMetrology()
  const [profiles, setProfiles] = useState<CalibrationProfile[]>([])
  const [form, setForm] = useState<CalibrationProfileInput>(
    initialProfile(),
  )
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  async function loadProfiles() {
    const nextProfiles = await energyApi.listCalibrations()
    setProfiles(nextProfiles)
  }

  useEffect(() => {
    let mounted = true
    energyApi
      .listCalibrations()
      .then((nextProfiles) => {
        if (mounted) setProfiles(nextProfiles)
      })
      .catch((caughtError: unknown) => {
        if (mounted) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load calibration profiles.',
          )
        }
      })
    return () => {
      mounted = false
    }
  }, [])

  const selectedDeviceId =
    form.device_id || devices[0]?.device.device_id || ''

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      await energyApi.createCalibration({
        ...form,
        device_id: selectedDeviceId,
      })
      await loadProfiles()
      setForm(initialProfile(selectedDeviceId))
      setShowForm(false)
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to create calibration profile.',
      )
    } finally {
      setIsSaving(false)
    }
  }

  async function changeStatus(
    profile: CalibrationProfile,
    status: 'active' | 'retired',
  ) {
    setError(null)
    try {
      await energyApi.updateCalibration(profile.calibration_id, {
        active_or_retired_status: status,
      })
      await loadProfiles()
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to update calibration status.',
      )
    }
  }

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Measurement lineage</p>
          <h1>Calibration profiles</h1>
          <p>
            Track gain, phase, power, reference instrument, operator, and
            status metadata used for every preserved reading.
          </p>
        </div>
        <button
          className="button button--primary"
          type="button"
          onClick={() => setShowForm((current) => !current)}
        >
          <Plus size={16} aria-hidden="true" />
          New calibration
        </button>
      </section>

      {error && <div className="error-banner">{error}</div>}

      {showForm && (
        <section className="panel inline-form-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Create immutable lineage</p>
              <h2>New calibration profile</h2>
            </div>
          </div>
          <form className="settings-grid" onSubmit={handleSubmit}>
            <label className="form-field">
              <span>Calibration ID</span>
              <input
                required
                value={form.calibration_id}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    calibration_id: event.target.value,
                  }))
                }
                placeholder="CAL-2026-002"
              />
            </label>
            <label className="form-field">
              <span>Device</span>
              <select
                required
                value={selectedDeviceId}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    device_id: event.target.value,
                  }))
                }
              >
                {devices.map((item) => (
                  <option
                    key={item.device.device_id}
                    value={item.device.device_id}
                  >
                    {item.device.display_name}
                  </option>
                ))}
              </select>
            </label>
            <label className="form-field">
              <span>Calibration date</span>
              <input
                type="datetime-local"
                required
                value={form.calibration_date.slice(0, 16)}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    calibration_date: new Date(
                      event.target.value,
                    ).toISOString(),
                  }))
                }
              />
            </label>
            <label className="form-field">
              <span>Voltage gain correction</span>
              <input
                type="number"
                min="0.8"
                max="1.2"
                step="0.0001"
                value={form.voltage_gain_correction}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    voltage_gain_correction: Number(event.target.value),
                  }))
                }
              />
            </label>
            <label className="form-field">
              <span>Current gain correction</span>
              <input
                type="number"
                min="0.8"
                max="1.2"
                step="0.0001"
                value={form.current_gain_correction}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    current_gain_correction: Number(event.target.value),
                  }))
                }
              />
            </label>
            <label className="form-field">
              <span>Power gain correction</span>
              <input
                type="number"
                min="0.8"
                max="1.2"
                step="0.0001"
                value={form.power_gain_correction}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    power_gain_correction: Number(event.target.value),
                  }))
                }
              />
            </label>
            <label className="form-field">
              <span>Phase correction (degrees)</span>
              <input
                type="number"
                min="-20"
                max="20"
                step="0.001"
                value={form.phase_correction_degrees}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    phase_correction_degrees: Number(event.target.value),
                  }))
                }
              />
            </label>
            <label className="form-field form-field--wide">
              <span>Reference instrument notes</span>
              <textarea
                value={form.reference_instrument_notes}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    reference_instrument_notes: event.target.value,
                  }))
                }
              />
            </label>
            <label className="form-field form-field--wide">
              <span>Temperature compensation notes</span>
              <textarea
                value={form.temperature_compensation_notes}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    temperature_compensation_notes: event.target.value,
                  }))
                }
              />
            </label>
            <label className="form-field form-field--wide">
              <span>Operator notes</span>
              <textarea
                value={form.operator_notes}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    operator_notes: event.target.value,
                  }))
                }
              />
            </label>
            <div className="settings-actions">
              <button
                className="button button--primary"
                type="submit"
                disabled={isSaving}
              >
                {isSaving ? 'Creating...' : 'Create profile'}
              </button>
            </div>
          </form>
        </section>
      )}

      <section className="calibration-grid">
        {profiles.map((profile) => (
          <article className="panel calibration-card" key={profile.calibration_id}>
            <div className="device-card-heading">
              <span className="health-icon">
                <BadgeCheck size={18} aria-hidden="true" />
              </span>
              <div>
                <h2>{profile.calibration_id}</h2>
                <p>{profile.device_id}</p>
              </div>
              <span
                className={`badge ${
                  profile.active_or_retired_status === 'active'
                    ? 'badge--normal'
                    : 'badge--warning'
                }`}
              >
                {profile.active_or_retired_status}
              </span>
            </div>
            <dl className="calibration-values">
              <div><dt>Voltage gain</dt><dd>{profile.voltage_gain_correction.toFixed(6)}</dd></div>
              <div><dt>Current gain</dt><dd>{profile.current_gain_correction.toFixed(6)}</dd></div>
              <div><dt>Power gain</dt><dd>{profile.power_gain_correction.toFixed(6)}</dd></div>
              <div><dt>Phase correction</dt><dd>{profile.phase_correction_degrees.toFixed(4)}°</dd></div>
            </dl>
            <div className="calibration-notes">
              <p><strong>Reference:</strong> {profile.reference_instrument_notes || 'Not recorded'}</p>
              <p><strong>Operator:</strong> {profile.operator_notes || 'Not recorded'}</p>
            </div>
            <div className="device-card-footer">
              <span>{new Date(profile.calibration_date).toLocaleDateString()}</span>
              <button
                className="button button--small"
                type="button"
                onClick={() =>
                  changeStatus(
                    profile,
                    profile.active_or_retired_status === 'active'
                      ? 'retired'
                      : 'active',
                  )
                }
              >
                <RotateCcw size={13} aria-hidden="true" />
                {profile.active_or_retired_status === 'active'
                  ? 'Retire'
                  : 'Reactivate'}
              </button>
            </div>
          </article>
        ))}
      </section>
    </MetrologyShell>
  )
}
