import { useCallback, useEffect, useRef, useState } from 'react'

import { energyApi } from '../api'
import type {
  DeviceOverview,
  MeterDashboardSummary,
  MeterReading,
  MeterWarning,
} from '../types'

interface MetrologyState {
  summary: MeterDashboardSummary | null
  devices: DeviceOverview[]
  readings: MeterReading[]
  warnings: MeterWarning[]
}

const EMPTY_STATE: MetrologyState = {
  summary: null,
  devices: [],
  readings: [],
  warnings: [],
}

export function useMetrology(deviceId?: string) {
  const [data, setData] = useState<MetrologyState>(EMPTY_STATE)
  const [isLoading, setIsLoading] = useState(true)
  const [isWorking, setIsWorking] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const mountedRef = useRef(true)

  const refresh = useCallback(async () => {
    const [summary, devices, readings, warnings] = await Promise.all([
      energyApi.getMetrologySummary(),
      energyApi.listDeviceOverviews(),
      energyApi.listMeterReadings(deviceId, 500),
      energyApi.listMeterWarnings(deviceId),
    ])
    if (!mountedRef.current) return
    setData({ summary, devices, readings, warnings })
    setLastUpdated(new Date())
    setError(null)
  }, [deviceId])

  useEffect(() => {
    mountedRef.current = true
    refresh()
      .catch((caughtError: unknown) => {
        if (mountedRef.current) {
          setError(
            caughtError instanceof Error
              ? caughtError.message
              : 'Unable to load metrology data.',
          )
        }
      })
      .finally(() => {
        if (mountedRef.current) setIsLoading(false)
      })
    const timer = window.setInterval(() => {
      refresh().catch(() => undefined)
    }, 3_000)
    return () => {
      mountedRef.current = false
      window.clearInterval(timer)
    }
  }, [refresh])

  const acknowledgeWarning = useCallback(
    async (warningId: string) => {
      setIsWorking(true)
      try {
        await energyApi.acknowledgeMeterWarning(warningId)
        await refresh()
      } catch (caughtError) {
        setError(
          caughtError instanceof Error
            ? caughtError.message
            : 'Unable to acknowledge warning.',
        )
      } finally {
        setIsWorking(false)
      }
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
    acknowledgeWarning,
  }
}
