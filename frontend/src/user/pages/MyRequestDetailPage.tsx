import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { num, signed } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import { InspectionLogTable } from '../../shared/InspectionLogs'
import type { InspectionDetail } from '../../shared/types'
import { ErrorState, Loading, PageHeader, StatusBadge } from '../../shared/ui'
import { stationLink } from './DashboardPage'

export default function MyRequestDetailPage() {
  const { id = '' } = useParams()
  const location = useLocation()
  const navigate = useNavigate()
  const detail = useQuery(() => api<InspectionDetail>('/api/inspections/my-detail', { id: Number(id) }), [id])
  const fromList = (location.state as { fromList?: boolean } | null)?.fromList
  const back = fromList ? (
    <button type="button" className="btn btn-ghost btn-sm" onClick={() => navigate(-1)}>
      ← 목록으로
    </button>
  ) : (
    <Link to="/my-requests" className="btn btn-ghost btn-sm">
      ← 내 점검 요청
    </Link>
  )
  const d = detail.data

  return (
    <>
      <PageHeader title={`점검 요청 #${id}`}>{back}</PageHeader>
      {detail.error ? (
        <ErrorState error={detail.error} onRetry={detail.reload} />
      ) : !d ? (
        <Loading />
      ) : (
        <>
          <section className="card">
            <dl className="kv kv-wide">
              <div>
                <dt>대여소</dt>
                <dd>
                  <Link to={stationLink(d.station_id, d.period_start)}>
                    {d.station_name} ({d.station_id})
                  </Link>
                </dd>
              </div>
              <div>
                <dt>조회 기간</dt>
                <dd>
                  {d.period_start} ~ {d.period_end}
                </dd>
              </div>
              <div>
                <dt>요청 시 순유출</dt>
                <dd>{d.net_outflow_count == null ? '-' : `${signed(d.net_outflow_count)}건`}</dd>
              </div>
              <div>
                <dt>상태</dt>
                <dd>
                  <StatusBadge status={d.status} name={d.status_name} />
                </dd>
              </div>
              <div>
                <dt>요청 시각</dt>
                <dd>{d.created_at}</dd>
              </div>
              <div>
                <dt>점검 사유</dt>
                <dd className="pre">{d.reason}</dd>
              </div>
              <div>
                <dt>처리 결과</dt>
                <dd className="pre">{d.result_note ?? '-'}</dd>
              </div>
              <div>
                <dt>재배치 수량</dt>
                <dd>{d.relocation_qty == null ? '-' : `${num(d.relocation_qty)}대`}</dd>
              </div>
              <div>
                <dt>처리자 · 처리 시각</dt>
                <dd>
                  {d.handled_by_name ?? '-'} · {d.handled_at ?? '-'}
                </dd>
              </div>
            </dl>
          </section>
          <section className="card" aria-labelledby="logs-title">
            <h2 id="logs-title" className="card-title">
              처리 이력
            </h2>
            <InspectionLogTable logs={d.logs ?? []} />
          </section>
        </>
      )}
    </>
  )
}
