import { useMemo, useState } from 'react'
import { api } from '../../shared/api'
import { addHours, hourStarts, signClass, signed } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { Period } from '../../shared/types'
import { ErrorState, Loading } from '../../shared/ui'

interface Side {
  start: string
  end: string
  value: number | null
  available: boolean
}

interface CompareResponse {
  metric: string
  unit: string
  hours: number
  base: Side
  compare: Side
  diff: number | null
  uploaded_at: string | null
}

const NO_DATA = '비교 기간 데이터 없음'

export default function CompareCard({ periods, region, station }: { periods: Period[]; region: string; station: string }) {
  const options = useMemo(() => {
    const set = new Set<string>()
    periods.forEach((p) => hourStarts(p.period_start, p.period_end).forEach((h) => set.add(h)))
    return [...set].sort()
  }, [periods])

  const [base, setBase] = useState(options[0] ?? '')
  const [compare, setCompare] = useState(options[1] ?? options[0] ?? '')
  const [hours, setHours] = useState(1)

  const res = useQuery(
    () =>
      api<CompareResponse>('/api/dashboard/compare', {
        base_start: base,
        compare_start: compare,
        hours,
        region_id: region || null,
        station_id: station || null,
      }),
    [base, compare, hours, region, station],
    !!base && !!compare,
  )

  const unit = res.data?.unit ?? '건'
  const sideView = (title: string, s: Side | undefined, fallbackStart: string) => (
    <div className="compare-side">
      <span className="compare-label">{title}</span>
      <span className="compare-range">
        {(s?.start ?? fallbackStart).slice(0, 16)} ~ {(s?.end ?? addHours(fallbackStart, hours)).slice(11, 16)}
      </span>
      {s && s.available && s.value != null ? (
        <strong className={`compare-value ${signClass(s.value)}`}>
          {signed(s.value)}
          <small>{unit}</small>
        </strong>
      ) : (
        <span className="compare-missing">{NO_DATA}</span>
      )}
    </div>
  )

  return (
    <section className="card" aria-labelledby="compare-title">
      <h2 id="compare-title" className="card-title">
        기간 비교 · 출근 시간 순유출 건수
      </h2>
      <div className="filter-row">
        <div className="filter">
          <label htmlFor="cmp-base">기준 구간 시작</label>
          <select id="cmp-base" value={base} onChange={(e) => setBase(e.target.value)}>
            {options.map((o) => (
              <option key={o} value={o}>
                {o.slice(0, 16)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter">
          <label htmlFor="cmp-compare">비교 구간 시작</label>
          <select id="cmp-compare" value={compare} onChange={(e) => setCompare(e.target.value)}>
            {options.map((o) => (
              <option key={o} value={o}>
                {o.slice(0, 16)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter">
          <label htmlFor="cmp-hours">구간 길이</label>
          <select id="cmp-hours" value={hours} onChange={(e) => setHours(Number(e.target.value))}>
            {[1, 2, 3].map((h) => (
              <option key={h} value={h}>
                {h}시간
              </option>
            ))}
          </select>
        </div>
      </div>
      {res.error ? (
        <ErrorState error={res.error} onRetry={res.reload} />
      ) : !res.data ? (
        <Loading />
      ) : (
        <>
          <div className="compare-grid" aria-busy={res.loading}>
            {sideView('기준', res.data.base, base)}
            {sideView('비교', res.data.compare, compare)}
            <div className="compare-side compare-diff">
              <span className="compare-label">차이 (비교 − 기준)</span>
              {res.data.diff != null ? (
                <strong className={`compare-value ${signClass(res.data.diff)}`}>
                  {signed(res.data.diff)}
                  <small>{unit}</small>
                </strong>
              ) : (
                <span className="compare-missing">{NO_DATA}</span>
              )}
            </div>
          </div>
          <p className="card-foot">
            같은 권역·대여소 조건, 같은 길이({res.data.hours}시간)로 비교합니다. 현재 결과 업로드 시각 {res.data.uploaded_at ?? '-'}
          </p>
        </>
      )}
    </section>
  )
}
