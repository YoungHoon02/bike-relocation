import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { buildQuery, num, signClass, signed } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { Meta } from '../../shared/types'
import { EmptyState, ErrorState, Loading, MetaBar, NoResultState, Notice, PageHeader } from '../../shared/ui'
import FavoriteButton from '../components/FavoriteButton'
import { PeriodSelect } from '../components/Filters'
import { usePeriods } from '../periods'
import { stationLink } from './DashboardPage'

interface FavoriteItem {
  station_id: string
  station_name: string | null
  region_name: string | null
  capacity: number | null
  checkout_count: number | null
  return_count: number | null
  net_outflow_count: number | null
  found: boolean
}

export default function FavoritesPage() {
  const [sp, setSp] = useSearchParams()
  const periods = usePeriods()
  const period = sp.get('period') || periods.data?.items[0]?.period_start || ''
  const [error, setError] = useState('')
  const hasPeriods = !!periods.data?.items.length

  const list = useQuery(
    () => api<{ meta: Meta; items: FavoriteItem[] }>('/api/favorites/list', { period_start: period || null }),
    [period],
    !!periods.data,
  )

  if (periods.loading && !periods.data) return <Loading />
  if (periods.error) return <ErrorState error={periods.error} onRetry={periods.reload} />

  const data = list.data

  return (
    <>
      <PageHeader title="관심 대여소" />
      {hasPeriods && (
        <section className="card filter-card" aria-label="조회 조건">
          <div className="filter-row">
            <PeriodSelect id="fav-period" periods={periods.data!.items} value={period} onChange={(v) => setSp(buildQuery({ period: v }), { replace: true })} />
          </div>
        </section>
      )}
      {error && <Notice kind="error">{error}</Notice>}
      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : !data ? (
        <Loading />
      ) : (
        <div aria-busy={list.loading}>
          {data.meta && <MetaBar meta={data.meta} />}
          {!data.meta?.has_any_result && <NoResultState />}
          {data.items.length === 0 ? (
            <EmptyState>
              <p className="state-sub">
                <Link to="/stations">대여소 목록</Link>에서 ☆ 버튼으로 관심 대여소를 추가하세요.
              </p>
            </EmptyState>
          ) : (
            <section className="card">
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      <th scope="col">
                        <span className="sr-only">해제</span>
                      </th>
                      <th scope="col">대여소</th>
                      <th scope="col">권역</th>
                      <th scope="col" className="num">거치 용량</th>
                      <th scope="col" className="num">대여</th>
                      <th scope="col" className="num">반납</th>
                      <th scope="col" className="num">순유출</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((f) => (
                      <tr key={f.station_id}>
                        <td>
                          <FavoriteButton
                            stationId={f.station_id}
                            stationName={f.station_name ?? f.station_id}
                            active
                            onChanged={() => {
                              setError('')
                              list.reload()
                            }}
                            onError={setError}
                          />
                        </td>
                        <td>
                          <Link to={stationLink(f.station_id, period)}>
                            {f.station_name ?? f.station_id} <span className="muted">({f.station_id})</span>
                          </Link>
                        </td>
                        <td>{f.region_name ?? '-'}</td>
                        {f.found ? (
                          <>
                            <td className="num">{num(f.capacity)}</td>
                            <td className="num">{num(f.checkout_count)}</td>
                            <td className="num">{num(f.return_count)}</td>
                            <td className={`num ${signClass(f.net_outflow_count)}`}>{signed(f.net_outflow_count)}</td>
                          </>
                        ) : (
                          <td colSpan={4} className="muted">
                            선택 기간 결과에 없음
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </div>
      )}
    </>
  )
}
