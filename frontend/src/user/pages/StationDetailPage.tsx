import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { addHours, buildQuery, hourLabel, num, signClass, signed } from '../../shared/format'
import { useFieldErrors, useQuery } from '../../shared/hooks'
import type { HourlyRow, InspectionItem, Meta } from '../../shared/types'
import { CandidateBadge, EmptyState, ErrorState, Field, Loading, MetaBar, NoResultState, Notice, PageHeader, StatusBadge } from '../../shared/ui'
import FavoriteButton from '../components/FavoriteButton'
import { usePeriods } from '../periods'

interface Detail {
  meta: Meta
  found: boolean
  station?: { station_id: string; station_name: string; region_id: string; region_name: string; capacity: number }
  totals?: { checkout_count: number; return_count: number; net_outflow_count: number }
  hourly?: HourlyRow[]
  is_candidate?: boolean
  candidate_reason?: string | null
  is_favorite?: boolean
  my_requests?: InspectionItem[]
}

export default function StationDetailPage() {
  const { stationId = '' } = useParams()
  const [sp] = useSearchParams()
  const location = useLocation()
  const navigate = useNavigate()
  const periods = usePeriods()
  const period = sp.get('period') || periods.data?.items[0]?.period_start || ''
  const region = sp.get('region') ?? ''
  const [favError, setFavError] = useState('')

  const detail = useQuery(() => api<Detail>('/api/stations/detail', { period_start: period, station_id: stationId }), [period, stationId], !!period)

  const fromList = (location.state as { fromList?: boolean } | null)?.fromList
  const back = fromList ? (
    <button type="button" className="btn btn-ghost btn-sm" onClick={() => navigate(-1)}>
      ← 목록으로
    </button>
  ) : (
    <Link className="btn btn-ghost btn-sm" to={`/stations${buildQuery({ period, region })}`}>
      ← 대여소 목록
    </Link>
  )

  if (periods.error) return <ErrorState error={periods.error} onRetry={periods.reload} />
  if (periods.data && (!periods.data.has_any_result || periods.data.items.length === 0))
    return (
      <>
        <PageHeader title={`대여소 ${stationId}`}>{back}</PageHeader>
        <NoResultState />
      </>
    )

  const d = detail.data
  const st = d?.found ? d.station : undefined

  return (
    <>
      <PageHeader title={st ? st.station_name : `대여소 ${stationId}`}>{back}</PageHeader>
      {detail.error ? (
        <ErrorState error={detail.error} onRetry={detail.reload} />
      ) : !d ? (
        <Loading />
      ) : !d.meta.has_any_result ? (
        <NoResultState />
      ) : (
        <div aria-busy={detail.loading}>
          <MetaBar meta={d.meta} />
          {!d.found || !st || !d.totals ? (
            <EmptyState />
          ) : (
            <>
              {favError && <Notice kind="error">{favError}</Notice>}
              <section className="card station-head">
                <dl className="kv">
                  <div>
                    <dt>대여소 ID</dt>
                    <dd>{st.station_id}</dd>
                  </div>
                  <div>
                    <dt>권역</dt>
                    <dd>{st.region_name}</dd>
                  </div>
                  <div>
                    <dt>거치 용량</dt>
                    <dd>{num(st.capacity)}대</dd>
                  </div>
                </dl>
                <FavoriteButton
                  stationId={st.station_id}
                  stationName={st.station_name}
                  active={!!d.is_favorite}
                  withText
                  onChanged={() => {
                    setFavError('')
                    detail.reload()
                  }}
                  onError={setFavError}
                />
              </section>
              <div className="kpi-grid kpi-grid-3">
                <div className="card kpi">
                  <span className="kpi-label">기간 대여</span>
                  <strong className="kpi-value">
                    {num(d.totals.checkout_count)}
                    <small>{d.meta.unit}</small>
                  </strong>
                </div>
                <div className="card kpi">
                  <span className="kpi-label">기간 반납</span>
                  <strong className="kpi-value">
                    {num(d.totals.return_count)}
                    <small>{d.meta.unit}</small>
                  </strong>
                </div>
                <div className="card kpi">
                  <span className="kpi-label">기간 순유출</span>
                  <strong className={`kpi-value ${signClass(d.totals.net_outflow_count)}`}>
                    {signed(d.totals.net_outflow_count)}
                    <small>{d.meta.unit}</small>
                  </strong>
                </div>
              </div>
              {d.is_candidate ? (
                <Notice kind="warn">
                  <CandidateBadge /> {d.candidate_reason}
                </Notice>
              ) : (
                d.candidate_reason && <Notice>{d.candidate_reason}</Notice>
              )}
              <section className="card" aria-labelledby="hourly-title">
                <h2 id="hourly-title" className="card-title">
                  시간대별 집계 <small>(단위: {d.meta.unit})</small>
                </h2>
                {!d.hourly?.length ? (
                  <EmptyState />
                ) : (
                  <div className="table-wrap">
                    <table className="table">
                      <thead>
                        <tr>
                          <th scope="col">시간대</th>
                          <th scope="col" className="num">대여</th>
                          <th scope="col" className="num">반납</th>
                          <th scope="col" className="num">순유출</th>
                        </tr>
                      </thead>
                      <tbody>
                        {d.hourly.map((h) => (
                          <tr key={h.hour_start}>
                            <td>
                              {hourLabel(h.hour_start)} ~ {hourLabel(addHours(h.hour_start, 1))}
                            </td>
                            <td className="num">{num(h.checkout_count)}</td>
                            <td className="num">{num(h.return_count)}</td>
                            <td className={`num ${signClass(h.net_outflow_count)}`}>{signed(h.net_outflow_count)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
              <InspectionSection stationId={st.station_id} period={period} requests={d.my_requests ?? []} onCreated={detail.reload} />
            </>
          )}
        </div>
      )}
    </>
  )
}

function InspectionSection({ stationId, period, requests, onCreated }: { stationId: string; period: string; requests: InspectionItem[]; onCreated: () => void }) {
  const { can, hasMenu } = useAuth()
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState('')
  const { errors, setErrors, formError, applyError, reset } = useFieldErrors()
  const canCreate = can('my_requests', 'CREATE')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    reset()
    setDone('')
    if (!reason.trim()) {
      setErrors({ reason: '점검 사유를 입력하세요.' })
      return
    }
    setBusy(true)
    try {
      await api('/api/inspections/create', { station_id: stationId, period_start: period, reason: reason.trim() })
      setReason('')
      setDone('재배치 점검 요청을 등록했습니다.')
      onCreated()
    } catch (err) {
      applyError(err, ['reason'])
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card" aria-labelledby="inspection-title">
      <h2 id="inspection-title" className="card-title">
        재배치 점검 요청
      </h2>
      {canCreate ? (
        <form className="form" onSubmit={submit} noValidate>
          {formError && <Notice kind="error">{formError}</Notice>}
          {done && <Notice kind="success">{done}</Notice>}
          <Field label="점검 사유" htmlFor="insp-reason" error={errors.reason}>
            <textarea
              id="insp-reason"
              rows={3}
              maxLength={1000}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              aria-invalid={!!errors.reason}
              aria-describedby={errors.reason ? 'insp-reason-error' : undefined}
              placeholder="예: 출근 시간 순유출이 커서 현장 재배치 확인이 필요합니다."
            />
          </Field>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? '등록 중…' : '점검 요청'}
          </button>
        </form>
      ) : (
        <p className="muted">점검 요청 등록 권한이 없습니다.</p>
      )}

      <h3 className="sub-title">이 대여소에 대한 내 요청</h3>
      {requests.length === 0 ? (
        <p className="muted">등록한 요청이 없습니다.</p>
      ) : (
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">요청 시각</th>
                <th scope="col">기간</th>
                <th scope="col">사유</th>
                <th scope="col">상태</th>
                <th scope="col">처리 결과</th>
              </tr>
            </thead>
            <tbody>
              {requests.map((r) => (
                <tr key={r.id}>
                  <td>{hasMenu('my_requests') ? <Link to={`/my-requests/${r.id}`}>{r.created_at}</Link> : r.created_at}</td>
                  <td>
                    {r.period_start.slice(0, 16)} ~ {r.period_end.slice(11, 16)}
                  </td>
                  <td className="pre">{r.reason}</td>
                  <td>
                    <StatusBadge status={r.status} name={r.status_name} />
                  </td>
                  <td className="pre">
                    {r.result_note ?? '-'}
                    {r.relocation_qty != null && <span className="muted"> · 재배치 {num(r.relocation_qty)}대</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
