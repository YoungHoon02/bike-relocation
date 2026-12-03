import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { buildQuery, num, signClass, signed } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { HourlyRow, Meta, SavedFilterValue, StationRow } from '../../shared/types'
import { CandidateBadge, EmptyState, ErrorState, Loading, MetaBar, NoResultState, PageHeader } from '../../shared/ui'
import CompareCard from '../components/CompareCard'
import { HourlyChart, RankingChart } from '../components/DashboardCharts'
import { CandidateToggle, PeriodSelect, RegionSelect } from '../components/Filters'
import SavedFilters from '../components/SavedFilters'
import { usePeriods } from '../periods'

interface Summary {
  meta: Meta
  kpi: { net_outflow_count: number; checkout_count: number; return_count: number }
  hourly: HourlyRow[]
  ranking: StationRow[]
  candidate_threshold: number
}

export function stationLink(stationId: string, period: string, region?: string) {
  return `/stations/${encodeURIComponent(stationId)}${buildQuery({ period, region })}`
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const [sp, setSp] = useSearchParams()
  const periods = usePeriods()
  const period = sp.get('period') || periods.data?.items[0]?.period_start || ''
  const region = sp.get('region') ?? ''
  const station = sp.get('station') ?? ''
  const candidate = sp.get('candidate') === '1'
  const [stationInput, setStationInput] = useState(station)

  useEffect(() => setStationInput(station), [station])

  const summary = useQuery(
    () =>
      api<Summary>('/api/dashboard/summary', {
        period_start: period,
        region_id: region || null,
        station_id: station || null,
        candidate_only: candidate,
        ranking_limit: 10,
      }),
    [period, region, station, candidate],
    !!period,
  )

  const update = (patch: Record<string, string | boolean | null>) => {
    const next = { period, region, station, candidate, ...patch }
    setSp(buildQuery(next), { replace: true })
  }

  const applyStation = (e: FormEvent) => {
    e.preventDefault()
    update({ station: stationInput.trim() })
  }

  const loadSaved = (f: SavedFilterValue) =>
    update({ period: f.period_start || period, region: f.region_id ?? '', station: f.station_id ?? '', candidate: !!f.candidate_only })

  if (periods.loading && !periods.data) return <Loading />
  if (periods.error) return <ErrorState error={periods.error} onRetry={periods.reload} />
  if (!periods.data?.has_any_result || periods.data.items.length === 0)
    return (
      <>
        <PageHeader title="대시보드" />
        <NoResultState />
      </>
    )

  const s = summary.data
  const empty = !!s && (!s.meta.has_period_result || s.hourly.length === 0)

  return (
    <>
      <PageHeader title="대시보드" />
      <section className="card filter-card" aria-label="조회 조건">
        <div className="filter-row">
          <PeriodSelect id="db-period" periods={periods.data.items} value={period} onChange={(v) => update({ period: v })} />
          <RegionSelect id="db-region" period={period} value={region} onChange={(v) => update({ region: v })} />
          <form className="filter" onSubmit={applyStation}>
            <label htmlFor="db-station">대여소 ID</label>
            <div className="input-group">
              <input id="db-station" value={stationInput} onChange={(e) => setStationInput(e.target.value)} placeholder="예: 01167" inputMode="numeric" />
              <button type="submit" className="btn btn-ghost btn-sm">
                적용
              </button>
            </div>
          </form>
          <CandidateToggle id="db-candidate" checked={candidate} onChange={(v) => update({ candidate: v })} />
        </div>
        <SavedFilters
          current={{ period_start: period, region_id: region || null, station_id: station || null, candidate_only: candidate }}
          onLoad={loadSaved}
        />
      </section>

      {summary.error ? (
        <ErrorState error={summary.error} onRetry={summary.reload} />
      ) : !s ? (
        <Loading />
      ) : !s.meta.has_any_result ? (
        <NoResultState />
      ) : (
        <div aria-busy={summary.loading}>
          <MetaBar meta={s.meta} />
          {empty ? (
            <EmptyState />
          ) : (
            <>
              <div className="kpi-grid">
                <div className="card kpi">
                  <span className="kpi-label">출근 시간 순유출 건수</span>
                  <strong className={`kpi-value ${signClass(s.kpi.net_outflow_count)}`}>
                    {signed(s.kpi.net_outflow_count)}
                    <small>{s.meta.unit}</small>
                  </strong>
                  <span className="kpi-sub">대여 − 반납 · 후보 기준 +{s.candidate_threshold}건 이상</span>
                </div>
                <div className="card kpi">
                  <span className="kpi-label">출근 시간 대여 건수</span>
                  <strong className="kpi-value">
                    {num(s.kpi.checkout_count)}
                    <small>{s.meta.unit}</small>
                  </strong>
                  <span className="kpi-sub">반납 {num(s.kpi.return_count)}건</span>
                </div>
              </div>
              <div className="chart-grid">
                <HourlyChart rows={s.hourly} />
                <RankingChart rows={s.ranking} onSelect={(id) => navigate(stationLink(id, period, region))} />
              </div>
              {s.ranking.length > 0 && <RankingTable rows={s.ranking} period={period} region={region} />}
            </>
          )}
        </div>
      )}

      <CompareCard periods={periods.data.items} region={region} station={station} />
    </>
  )
}

function RankingTable({ rows, period, region }: { rows: StationRow[]; period: string; region: string }) {
  return (
    <section className="card" aria-labelledby="ranking-table-title">
      <h2 id="ranking-table-title" className="card-title">
        순유출 순위표
      </h2>
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col" className="num">순위</th>
              <th scope="col">대여소</th>
              <th scope="col">권역</th>
              <th scope="col" className="num">거치 용량</th>
              <th scope="col" className="num">대여</th>
              <th scope="col" className="num">반납</th>
              <th scope="col" className="num">순유출</th>
              <th scope="col">후보</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.station_id}>
                <td className="num">{r.rank}</td>
                <td>
                  <Link to={stationLink(r.station_id, period, region)}>
                    {r.station_name} <span className="muted">({r.station_id})</span>
                  </Link>
                </td>
                <td>{r.region_name}</td>
                <td className="num">{num(r.capacity)}</td>
                <td className="num">{num(r.checkout_count)}</td>
                <td className="num">{num(r.return_count)}</td>
                <td className={`num ${signClass(r.net_outflow_count)}`}>{signed(r.net_outflow_count)}</td>
                <td>{r.is_candidate && <CandidateBadge />}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
