import { Link, NavLink } from 'react-router-dom'
import { Zap } from 'lucide-react'

import type { SimulationStatus } from '../types'

interface AppHeaderProps {
  simulation?: SimulationStatus | null
  lastUpdated?: Date | null
  onlineDevices?: number
  deviceCount?: number
}

export function AppHeader({
  simulation,
  lastUpdated,
  onlineDevices,
  deviceCount,
}: AppHeaderProps) {
  const isSimulation = simulation !== undefined
  const active = isSimulation
    ? Boolean(simulation?.running)
    : Boolean(deviceCount && onlineDevices)

  return (
    <header className="topbar">
      <Link className="brand" to="/" aria-label="Smart Energy Monitor home">
        <span className="brand-mark">
          <Zap size={20} fill="currentColor" aria-hidden="true" />
        </span>
        <span>
          <strong>Smart Energy</strong>
          <small>Monitor Dashboard</small>
        </span>
      </Link>

      <nav className="product-nav" aria-label="Product navigation">
        <NavLink to="/" end>Overview</NavLink>
        <NavLink to="/devices">Devices</NavLink>
        <NavLink to="/live">Live</NavLink>
        <NavLink to="/energy-history">History</NavLink>
        <NavLink to="/calibrations">Calibration</NavLink>
        <NavLink to="/audit">Audit</NavLink>
        <NavLink to="/validation">Validation</NavLink>
        <NavLink to="/simulation">Simulator</NavLink>
      </nav>

      <div className="live-status" aria-live="polite">
        <span
          className={`live-dot ${
            active ? 'live-dot--pulse' : 'live-dot--paused'
          }`}
        />
        <span>
          <strong>
            {isSimulation
              ? simulation?.running
                ? 'Simulation active'
                : 'Simulation paused'
              : `${onlineDevices ?? 0}/${deviceCount ?? 0} devices online`}
          </strong>
          <small>
            {lastUpdated
              ? `Synced ${lastUpdated.toLocaleTimeString()}`
              : 'Connecting to monitor'}
          </small>
        </span>
      </div>
    </header>
  )
}
