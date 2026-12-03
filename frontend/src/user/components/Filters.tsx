import { api } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { useQuery } from '../../shared/hooks'
import type { Period, Region } from '../../shared/types'

export function PeriodSelect({ id, periods, value, onChange }: { id: string; periods: Period[]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="filter">
      <label htmlFor={id}>기준 기간</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {periods.map((p) => (
          <option key={p.period_start} value={p.period_start}>
            {p.period_start.slice(0, 16)} ~ {p.period_end.slice(11, 16)}
          </option>
        ))}
      </select>
    </div>
  )
}

export function RegionSelect({ id, period, value, onChange }: { id: string; period: string; value: string; onChange: (v: string) => void }) {
  const { can } = useAuth()
  const allowed = can('stations', 'VIEW')
  const regions = useQuery(() => api<{ items: Region[] }>('/api/regions/list', { period_start: period }), [period], allowed && !!period)
  if (!allowed) return null
  return (
    <div className="filter">
      <label htmlFor={id}>권역</label>
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)} disabled={!!regions.error}>
        <option value="">전체 권역</option>
        {regions.data?.items.map((r) => (
          <option key={r.region_id} value={r.region_id}>
            {r.region_name} ({r.station_count})
          </option>
        ))}
        {value && !regions.data?.items.some((r) => r.region_id === value) && <option value={value}>{value}</option>}
      </select>
      {regions.error && (
        <button type="button" className="link-button" onClick={regions.reload}>
          권역 목록을 불러오지 못했습니다 · 다시 시도
        </button>
      )}
    </div>
  )
}

export function CandidateToggle({ id, checked, onChange }: { id: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="filter filter-toggle">
      <input id={id} type="checkbox" role="switch" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <label htmlFor={id}>재배치 점검 후보만 보기</label>
    </div>
  )
}
