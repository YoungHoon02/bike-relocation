import { api } from '../shared/api'
import { useQuery } from '../shared/hooks'
import type { PeriodsResponse } from '../shared/types'

export const fetchPeriods = () => api<PeriodsResponse>('/api/periods/list')

export function usePeriods() {
  return useQuery(fetchPeriods, [])
}

export async function latestPeriodStart(): Promise<string | null> {
  const res = await fetchPeriods()
  return res.items[0]?.period_start ?? null
}
