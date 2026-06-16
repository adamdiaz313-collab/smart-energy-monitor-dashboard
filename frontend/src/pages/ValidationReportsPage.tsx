import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { BadgeCheck, FileUp, FlaskConical, Play } from 'lucide-react'

import { energyApi } from '../api'
import { MetrologyShell } from '../components/MetrologyShell'
import { useMetrology } from '../hooks/useMetrology'
import type {
  CalibrationProfile,
  ValidationReport,
  ValidationTestSummary,
} from '../types'

const CSV_HEADER =
  'timestamp,reference_voltage_rms,reference_current_rms,' +
  'reference_active_power_w,reference_energy_wh'

export function ValidationReportsPage() {
  const [deviceId, setDeviceId] = useState('')
  const { summary, devices, readings, lastUpdated } = useMetrology()
  const [profiles, setProfiles] = useState<CalibrationProfile[]>([])
  const [tests, setTests] = useState<ValidationTestSummary[]>([])
  const [selectedReport, setSelectedReport] =
    useState<ValidationReport | null>(null)
  const [testName, setTestName] = useState('Field comparison')
  const [calibrationId, setCalibrationId] = useState('')
  const [accuracyTarget, setAccuracyTarget] = useState(0.5)
  const [csv, setCsv] = useState(CSV_HEADER)
  const [error, setError] = useState<string | null>(null)
  const [isSaving, setIsSaving] = useState(false)

  async function loadSupportingData() {
    const [nextProfiles, nextTests] = await Promise.all([
      energyApi.listCalibrations(),
      energyApi.listValidationTests(),
    ])
    setProfiles(nextProfiles)
    setTests(nextTests)
    if (!selectedReport && nextTests.length) {
      setSelectedReport(
        await energyApi.getValidationReport(nextTests[0].id),
      )
    }
  }

  useEffect(() => {
    let mounted = true
    Promise.all([
      energyApi.listCalibrations(),
      energyApi.listValidationTests(),
    ])
      .then(async ([nextProfiles, nextTests]) => {
        if (!mounted) return
        setProfiles(nextProfiles)
        setTests(nextTests)
        if (nextTests.length) {
          const report = await energyApi.getValidationReport(nextTests[0].id)
          if (mounted) setSelectedReport(report)
        }
      })
      .catch((caughtError: unknown) => {
        if (mounted) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load validation reports.',
          )
        }
      })
    return () => {
      mounted = false
    }
  }, [])

  const selectedDeviceId =
    deviceId || devices[0]?.device.device_id || ''

  const deviceProfiles = useMemo(
    () =>
      profiles.filter(
        (profile) => profile.device_id === selectedDeviceId,
      ),
    [profiles, selectedDeviceId],
  )
  const activeProfile = deviceProfiles.find(
    (profile) => profile.active_or_retired_status === 'active',
  )
  const selectedCalibrationId = deviceProfiles.some(
    (profile) => profile.calibration_id === calibrationId,
  )
    ? calibrationId
    : activeProfile?.calibration_id ?? ''
  const selectedReadings = readings.filter(
    (reading) => reading.device_id === selectedDeviceId,
  )

  function loadStoredSamples() {
    const rows = selectedReadings
      .slice(0, 5)
      .reverse()
      .map((reading) =>
        [
          reading.timestamp,
          reading.voltage_rms,
          reading.current_rms,
          reading.active_power_w,
          reading.import_energy_wh,
        ].join(','),
      )
    setCsv([CSV_HEADER, ...rows].join('\n'))
  }

  async function handleFile(file: File | undefined) {
    if (!file) return
    setCsv(await file.text())
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setIsSaving(true)
    setError(null)
    try {
      const report = await energyApi.createValidationTestFromCsv(
        {
          test_name: testName,
          device_id: selectedDeviceId,
          calibration_id: selectedCalibrationId,
          test_date: new Date().toISOString(),
          accuracy_target_percent: accuracyTarget,
        },
        csv,
      )
      setSelectedReport(report)
      await loadSupportingData()
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to create validation report.',
      )
    } finally {
      setIsSaving(false)
    }
  }

  async function selectReport(testId: string) {
    setError(null)
    try {
      setSelectedReport(await energyApi.getValidationReport(testId))
    } catch (caughtError) {
      setError(
        caughtError instanceof Error
          ? caughtError.message
          : 'Unable to open validation report.',
      )
    }
  }

  return (
    <MetrologyShell summary={summary} lastUpdated={lastUpdated}>
      <section className="dashboard-title">
        <div>
          <p className="eyebrow">Reference comparison</p>
          <h1>Validation reports</h1>
          <p>
            Compare stored calibrated readings with reference measurements and
            evaluate every point against a configurable accuracy target.
          </p>
        </div>
      </section>
      {error && <div className="error-banner">{error}</div>}

      <div className="validation-layout">
        <section className="panel inline-form-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">New validation test</p>
              <h2>Reference measurement input</h2>
            </div>
            <FlaskConical size={20} className="section-icon" aria-hidden="true" />
          </div>
          <form className="validation-form" onSubmit={handleSubmit}>
            <div className="form-grid">
              <label className="form-field">
                <span>Test name</span>
                <input
                  required
                  value={testName}
                  onChange={(event) => setTestName(event.target.value)}
                />
              </label>
              <label className="form-field">
                <span>Device</span>
                <select
                  required
                  value={selectedDeviceId}
                  onChange={(event) => setDeviceId(event.target.value)}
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
                <span>Calibration ID</span>
                <select
                  required
                  value={selectedCalibrationId}
                  onChange={(event) =>
                    setCalibrationId(event.target.value)
                  }
                >
                  {deviceProfiles.map((profile) => (
                    <option
                      key={profile.calibration_id}
                      value={profile.calibration_id}
                    >
                      {profile.calibration_id} (
                      {profile.active_or_retired_status})
                    </option>
                  ))}
                </select>
              </label>
              <label className="form-field">
                <span>Accuracy target (%)</span>
                <input
                  type="number"
                  min="0.01"
                  max="20"
                  step="0.01"
                  value={accuracyTarget}
                  onChange={(event) =>
                    setAccuracyTarget(Number(event.target.value))
                  }
                />
              </label>
            </div>
            <label className="form-field csv-field">
              <span>Reference measurements CSV</span>
              <textarea
                value={csv}
                onChange={(event) => setCsv(event.target.value)}
                rows={9}
                spellCheck={false}
              />
            </label>
            <div className="validation-actions">
              <label className="button button--secondary file-button">
                <FileUp size={15} aria-hidden="true" />
                Upload CSV
                <input
                  className="sr-only"
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(event) =>
                    handleFile(event.target.files?.[0])
                  }
                />
              </label>
              <button
                className="button button--secondary"
                type="button"
                onClick={loadStoredSamples}
                disabled={!selectedReadings.length}
              >
                Use stored samples
              </button>
              <button
                className="button button--primary"
                type="submit"
                disabled={
                  isSaving ||
                  !selectedDeviceId ||
                  !selectedCalibrationId ||
                  !csv.includes('\n')
                }
              >
                <Play size={15} aria-hidden="true" />
                {isSaving ? 'Calculating...' : 'Run validation'}
              </button>
            </div>
          </form>
        </section>

        <section className="panel report-list-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Preserved test history</p>
              <h2>Validation tests</h2>
            </div>
          </div>
          <div className="report-list">
            {tests.map((test) => (
              <button
                className={`report-list-item ${
                  selectedReport?.id === test.id ? 'is-active' : ''
                }`}
                type="button"
                key={test.id}
                onClick={() => selectReport(test.id)}
              >
                <span
                  className={`report-result report-result--${test.result}`}
                >
                  {test.result}
                </span>
                <span>
                  <strong>{test.test_name}</strong>
                  <small>
                    {test.device_id} · {test.sample_count} samples
                  </small>
                </span>
                <b>{test.worst_case_error_percent.toFixed(3)}%</b>
              </button>
            ))}
          </div>
        </section>
      </div>

      {selectedReport && (
        <section className="panel validation-report">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Validation result</p>
              <h2>{selectedReport.test_name}</h2>
            </div>
            <span
              className={`validation-verdict validation-verdict--${selectedReport.result}`}
            >
              <BadgeCheck size={16} aria-hidden="true" />
              {selectedReport.result.toUpperCase()}
            </span>
          </div>
          <div className="validation-summary">
            <article>
              <small>Device</small>
              <strong>{selectedReport.device_id}</strong>
            </article>
            <article>
              <small>Calibration</small>
              <strong>{selectedReport.calibration_id}</strong>
            </article>
            <article>
              <small>Samples</small>
              <strong>{selectedReport.sample_count}</strong>
            </article>
            <article>
              <small>Mean error</small>
              <strong>{selectedReport.mean_error_percent.toFixed(4)}%</strong>
            </article>
            <article>
              <small>Worst case</small>
              <strong>
                {selectedReport.worst_case_error_percent.toFixed(4)}%
              </strong>
            </article>
            <article>
              <small>Accuracy target</small>
              <strong>
                ±{selectedReport.accuracy_target_percent.toFixed(3)}%
              </strong>
            </article>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Voltage error</th>
                  <th>Current error</th>
                  <th>Power error</th>
                  <th>Energy error</th>
                  <th>Point mean</th>
                  <th>Result</th>
                </tr>
              </thead>
              <tbody>
                {selectedReport.results.map((result) => (
                  <tr key={result.id}>
                    <td>{new Date(result.timestamp).toLocaleString()}</td>
                    <td>{result.voltage_error_percent.toFixed(4)}%</td>
                    <td>{result.current_error_percent.toFixed(4)}%</td>
                    <td>{result.active_power_error_percent.toFixed(4)}%</td>
                    <td>{result.energy_error_percent.toFixed(4)}%</td>
                    <td>{result.mean_error_percent.toFixed(4)}%</td>
                    <td>
                      <span
                        className={`report-result report-result--${result.result}`}
                      >
                        {result.result}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </MetrologyShell>
  )
}
