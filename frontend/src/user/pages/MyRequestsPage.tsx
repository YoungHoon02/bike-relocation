import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { STATUS_NAMES, buildQuery, signed } from '../../shared/format'
import { useQuery, useScrollRestore } from '../../shared/hooks'
import type { InspectionItem, Paged } from '../../shared/types'
import { EmptyState, ErrorState, Loading, PageHeader, Pagination, StatusBadge } from '../../shared/ui'

const SIZE = 20

export default function MyRequestsPage() {
  const [sp, setSp] = useSearchParams()
  const status = sp.get('status') ?? ''
  const page = Math.max(1, Number(sp.get('page')) || 1)

  const list = useQuery(() => api<Paged<InspectionItem>>('/api/inspections/my-list', { status: status || null, page, size: SIZE }), [status, page])
  useScrollRestore(!!list.data && !list.loading)

  return (
    <>
      <PageHeader title="내 점검 요청" />
      <section className="card filter-card" aria-label="조회 조건">
        <div className="filter-row">
          <div className="filter">
            <label htmlFor="mr-status">상태</label>
            <select id="mr-status" value={status} onChange={(e) => setSp(buildQuery({ status: e.target.value }))}>
              <option value="">전체</option>
              {Object.entries(STATUS_NAMES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>
      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading />
      ) : list.data.items.length === 0 ? (
        <EmptyState />
      ) : (
        <section className="card" aria-busy={list.loading}>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">요청 시각</th>
                  <th scope="col">대여소</th>
                  <th scope="col">기간</th>
                  <th scope="col" className="num">순유출(요청 시)</th>
                  <th scope="col">상태</th>
                  <th scope="col">처리 결과</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <Link to={`/my-requests/${r.id}`} state={{ fromList: true }}>
                        {r.created_at}
                      </Link>
                    </td>
                    <td>
                      {r.station_name} <span className="muted">({r.station_id})</span>
                    </td>
                    <td>
                      {r.period_start.slice(0, 16)} ~ {r.period_end.slice(11, 16)}
                    </td>
                    <td className="num">{r.net_outflow_count == null ? '-' : `${signed(r.net_outflow_count)}건`}</td>
                    <td>
                      <StatusBadge status={r.status} name={r.status_name} />
                    </td>
                    <td className="pre">{r.result_note ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={list.data.total} onChange={(p) => setSp(buildQuery({ status, page: p > 1 ? p : null }))} />
        </section>
      )}
    </>
  )
}
