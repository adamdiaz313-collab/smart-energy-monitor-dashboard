import { useCallback, useEffect, useRef, useState } from 'react'

import { energyApi } from '../api'
import type {
  Circuit,
  CircuitInput,
  DashboardSummary,
  EnergyAnalytics,
  Reading,
  SimulationMode,
  SimulationStatus,
  UserSettings,
  WarningEvent,
} from '../types'

interface DashboardState {
  summary: DashboardSummary | null
  readings: Reading[]
  circuits: Circuit[]
  analytics: EnergyAnalytics | null
  simulation: SimulationStatus | null
  settings: UserSettings | null
  warnings: WarningEvent[]
}

const EMPTY_STATE: DashboardState = {
  summary: null,
  readings: [],
  circuits: [],
  analytics: null,
  simulation: null,
  settings: null,
  warnings: [],
}

export function useDashboard() {
  const [data, setData] = useState<DashboardState>(EMPTY_STATE)
  const [isLoading, setIsLoading] = useState(true)
  const [isWorking, setIsWorking] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const mountedRef = useRef(true)
  const requestInFlightRef = useRef(false)

  const refresh = useCallback(async () => {
    const [
      summary,
      readings,
      circuits,
      analytics,
      simulation,
      settings,
      warnings,
    ] = await Promise.all([
      energyApi.getSummary(),
      energyApi.listReadings(undefined, 300),
      energyApi.listCircuits(),
      energyApi.getAnalytics(),
      energyApi.getSimulationStatus(),
      energyApi.getSettings(),
      energyApi.listWarnings(),
    ])

    if (mountedRef.current) {
      setData({
        summary,
        readings,
        circuits,
        analytics,
        simulation,
        settings,
        warnings,
      })
      setLastUpdated(new Date())
      setError(null)
    }
  }, [])

  const perform = useCallback(
    async (action: () => Promise<unknown>) => {
      if (requestInFlightRef.current) return
      requestInFlightRef.current = true
      if (mountedRef.current) setIsWorking(true)
      try {
        await action()
        await refresh()
      } catch (caughtError) {
        if (mountedRef.current) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to update the monitor.',
          )
        }
      } finally {
        requestInFlightRef.current = false
        if (mountedRef.current) setIsWorking(false)
      }
    },
    [refresh],
  )

  const runTick = useCallback(async () => {
    if (requestInFlightRef.current) return
    requestInFlightRef.current = true
    try {
      await energyApi.tickSimulation()
      await refresh()
    } catch (caughtError) {
      if (mountedRef.current) {
        setError(
          caughtError instanceof Error
            ? caughtError.message
            : 'Unable to refresh live data.',
        )
      }
    } finally {
      requestInFlightRef.current = false
    }
  }, [refresh])

  useEffect(() => {
    mountedRef.current = true
    refresh()
      .catch((caughtError: unknown) => {
        if (mountedRef.current) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load dashboard data.',
          )
        }
      })
      .finally(() => {
        if (mountedRef.current) setIsLoading(false)
      })

    const timer = window.setInterval(runTick, 3_000)
    return () => {
      mountedRef.current = false
      window.clearInterval(timer)
    }
  }, [refresh, runTick])

  const saveCircuit = useCallback(
    async (input: CircuitInput, circuitId?: string) => {
      if (circuitId) {
        await energyApi.updateCircuit(circuitId, input)
      } else {
        await energyApi.addCircuit(input)
      }
      await refresh()
    },
    [refresh],
  )

  const saveSettings = useCallback(
    async (settings: UserSettings) => {
      await energyApi.updateSettings(settings)
      await refresh()
    },
    [refresh],
  )

  return {
    ...data,
    isLoading,
    isWorking,
    error,
    lastUpdated,
    refresh,
    generateReading: () => perform(energyApi.generateReading),
    pauseSimulation: () => perform(energyApi.pauseSimulation),
    resumeSimulation: () => perform(energyApi.resumeSimulation),
    resetSimulation: () => perform(energyApi.resetSimulation),
    configureSimulation: (mode: SimulationMode, speed: number) =>
      perform(() => energyApi.configureSimulation(mode, speed)),
    acknowledgeWarning: (id: string) =>
      perform(() => energyApi.acknowledgeWarning(id)),
    saveCircuit,
    saveSettings,
  }
}
