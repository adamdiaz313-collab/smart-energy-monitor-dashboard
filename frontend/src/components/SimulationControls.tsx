import {
  FastForward,
  Pause,
  Play,
  RotateCcw,
  Timer,
} from 'lucide-react'

import type { SimulationMode, SimulationStatus } from '../types'

interface SimulationControlsProps {
  simulation: SimulationStatus
  isWorking: boolean
  onPause: () => void
  onResume: () => void
  onReset: () => void
  onConfigure: (mode: SimulationMode, speed: number) => void
}

export function SimulationControls({
  simulation,
  isWorking,
  onPause,
  onResume,
  onReset,
  onConfigure,
}: SimulationControlsProps) {
  return (
    <section className="panel simulation-panel">
      <div className="simulation-clock">
        <span className="simulation-clock-icon">
          <Timer size={20} aria-hidden="true" />
        </span>
        <div>
          <p className="eyebrow">Simulated time</p>
          <strong>
            {new Date(simulation.simulated_time).toLocaleString([], {
              dateStyle: 'medium',
              timeStyle: 'medium',
            })}
          </strong>
          <small>
            Energy uses simulated elapsed time, independent of refresh speed.
          </small>
        </div>
      </div>

      <div className="simulation-controls">
        <div className="mode-switch" aria-label="Simulation mode">
          <button
            className={simulation.mode === 'realtime' ? 'is-active' : ''}
            type="button"
            onClick={() => onConfigure('realtime', 1)}
            disabled={isWorking}
          >
            Real time
          </button>
          <button
            className={simulation.mode === 'fast' ? 'is-active' : ''}
            type="button"
            onClick={() => onConfigure('fast', 60)}
            disabled={isWorking}
          >
            <FastForward size={13} aria-hidden="true" />
            Fast
          </button>
        </div>

        {simulation.mode === 'fast' && (
          <label className="speed-control">
            <span>Speed</span>
            <select
              value={simulation.speed_multiplier}
              onChange={(event) =>
                onConfigure('fast', Number(event.target.value))
              }
              disabled={isWorking}
            >
              <option value="60">60x</option>
              <option value="300">300x</option>
              <option value="900">900x</option>
              <option value="3600">3600x</option>
            </select>
          </label>
        )}

        <button
          className="button button--secondary"
          type="button"
          onClick={simulation.running ? onPause : onResume}
          disabled={isWorking}
        >
          {simulation.running ? (
            <Pause size={15} aria-hidden="true" />
          ) : (
            <Play size={15} aria-hidden="true" />
          )}
          {simulation.running ? 'Pause' : 'Resume'}
        </button>
        <button
          className="button button--danger"
          type="button"
          onClick={onReset}
          disabled={isWorking}
        >
          <RotateCcw size={15} aria-hidden="true" />
          Reset
        </button>
      </div>
    </section>
  )
}
