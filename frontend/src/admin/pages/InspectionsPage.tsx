import { useEffect, useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { STATUS_NAMES, buildQuery, num, signed } from '../../shared/format'
import { useFieldErrors, useQuery, useScrollRestore } from '../../shared/hooks'
import { InspectionLogTable } from '../../shared/InspectionLogs'
import type { InspectionDetail, InspectionItem, Paged } from '../../shared/types'
import { Drawer, EmptyState, ErrorState, Field, Loading, Notice, PageHeader, Pagination, StatusBadge } from '../../shared/ui'

const SIZE = 20
const REASON_REQUIRED = ['DONE', 'ON_HOLD']
const TRANSITION_LABEL: Record<string, string> = { REVIEWING: '검토 중으로 변경', DONE: '완료 처리', ON_HOLD: '보류 처리' }

export default function InspectionsPage() {
  const [sp, setSp] = useSearchParams()
  const status = sp.get('status') ?? ''
  const station = sp.get('station') ?? ''
  const q = sp.get('q') ?? ''
  const page = Math.max(1, Number(sp.get('page')) || 1)
  const detailId = sp.get('detail')
  const [stationInput, setStationInput] = useState(station)
  const [qInput, setQInput] = useState(q)

  useEffect(() => {
    setStationInput(station)
    setQInput(q)
  }, [station, q])

  const list = useQuery(
    () => api<Paged<InspectionItem>>('/api/admin/inspections/list', { status: status || null, station_id: station || null, q: q || null, page, size: SIZE }),
    [status, station, q, page],
  )
  useScrollRestore(!!list.data && !list.loading)

  const update = (patch: Record<string, string | number | null>) => {
    const next = { status, station, q, page: 1 as number | null, ...patch }
    setSp(buildQuery({ ...next, page: next.page === 1 ? null : next.page }))
  }

  const setDetail = (id: number | null) => {
    const next = new URLSearchParams(sp)
    if (id == null) next.delete('detail')
    else next.set('detail', String(id))
    setSp(next)
  }

  const onSearch = (e: FormEvent) => {
    e.preventDefault()
    update({ station: stationInput.trim(), q: qInput.trim() })
  }

  return (
    <>
      <PageHeader title="조치 요청 관리" />
      <section className="card filter-card" aria-label="검색 조건">
        <form className="filter-row" onSubmit={onSearch}>
          <div className="filter">
            <label htmlFor="in-status">상태</label>
            <select id="in-status" value={status} onChange={(e) => update({ status: e.target.value })}>
              <option value="">전체</option>
              {Object.entries(STATUS_NAMES).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div className="filter">
            <label htmlFor="in-station">대여소 ID</label>
            <input id="in-station" value={stationInput} onChange={(e) => setStationInput(e.target.value)} placeholder="예: 01167" />
          </div>
          <div className="filter">
            <label htmlFor="in-q">검색</label>
            <input id="in-q" type="search" value={qInput} onChange={(e) => setQInput(e.target.value)} placeholder="대여소명·요청자" />
          </div>
          <div className="filter filter-end">
            <button type="submit" className="btn btn-primary btn-sm">
              검색
            </button>
          </div>
        </form>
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
                  <th scope="col">번호</th>
                  <th scope="col">요청 시각</th>
                  <th scope="col">대여소</th>
                  <th scope="col">요청자</th>
                  <th scope="col" className="num">순유출</th>
                  <th scope="col">상태</th>
                  <th scope="col">처리자 · 시각</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((r) => (
                  <tr key={r.id} className={String(r.id) === detailId ? 'row-selected' : undefined}>
                    <td>
                      <button type="button" className="link-button" onClick={() => setDetail(r.id)}>
                        #{r.id}
                      </button>
                    </td>
                    <td>{r.created_at}</td>
                    <td>
                      {r.station_name} <span className="muted">({r.station_id})</span>
                    </td>
                    <td>
                      {r.requester.display_name} <span className="muted">({r.requester.login_id})</span>
                    </td>
                    <td className="num">{r.net_outflow_count == null ? '-' : `${signed(r.net_outflow_count)}건`}</td>
                    <td>
                      <StatusBadge status={r.status} name={r.status_name} />
                    </td>
                    <td>
                      {r.handled_by_name ?? '-'}
                      {r.handled_at && <span className="muted block">{r.handled_at}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={list.data.total} onChange={(p) => update({ page: p })} />
        </section>
      )}

      {detailId && <InspectionDrawer id={Number(detailId)} onClose={() => setDetail(null)} onChanged={list.reload} />}
    </>
  )
}

const transitionCode = (t: NonNullable<InspectionDetail['allowed_transitions']>[number]) =>
  typeof t === 'string' ? t : t.to_status ?? t.code ?? ''

function InspectionDrawer({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { can } = useAuth()
  const detail = useQuery(() => api<InspectionDetail>('/api/admin/inspections/detail', { id }), [id])
  const [reason, setReason] = useState('')
  const [qty, setQty] = useState('')
  const [busy, setBusy] = useState('')
  const [notice, setNotice] = useState<{ kind: 'success' | 'warn' | 'error'; text: string } | null>(null)
  const { errors, setErrors, formError, applyError, reset } = useFieldErrors()
  const canUpdate = can('inspections', 'UPDATE')
  const d = detail.data

  const transition = async (to: string) => {
    if (!d) return
    reset()
    setNotice(null)
    if (REASON_REQUIRED.includes(to) && !reason.trim()) {
      setErrors({ reason: `${STATUS_NAMES[to]} 처리에는 사유가 필요합니다.` })
      return
    }
    const qtyNum = qty.trim() === '' ? null : Number(qty)
    if (qtyNum != null && (!Number.isInteger(qtyNum) || qtyNum < 0)) {
      setErrors({ relocation_qty: '재배치 수량은 0 이상의 정수로 입력하세요.' })
      return
    }
    setBusy(to)
    try {
      await api<InspectionItem>('/api/admin/inspections/transition', {
        id: d.id,
        version: d.version,
        to_status: to,
        reason: reason.trim() || null,
        relocation_qty: qtyNum,
      })
      setReason('')
      setQty('')
      setNotice({ kind: 'success', text: `${STATUS_NAMES[to]} 상태로 변경했습니다.` })
      detail.reload()
      onChanged()
    } catch (e) {
      const err = toApiError(e)
      if (err.status === 409) {
        const cur = err.body.current as InspectionItem | undefined
        setNotice({
          kind: 'warn',
          text: `${err.message} 현재 상태: ${cur ? `${STATUS_NAMES[cur.status] ?? cur.status} (버전 ${cur.version})` : '다시 조회한 값을 확인하세요'}. 작성한 사유는 유지됩니다.`,
        })
        detail.reload()
        onChanged()
      } else {
        applyError(err, ['reason', 'relocation_qty'])
      }
    } finally {
      setBusy('')
    }
  }

  const transitions = (d?.allowed_transitions ?? []).map(transitionCode).filter(Boolean)

  return (
    <Drawer title={`조치 요청 #${id}`} onClose={onClose}>
      {notice && <Notice kind={notice.kind}>{notice.text}</Notice>}
      {detail.error ? (
        <ErrorState error={detail.error} onRetry={detail.reload} />
      ) : !d ? (
        <Loading />
      ) : (
        <>
          <section className="drawer-section">
            <dl className="kv kv-wide">
              <div>
                <dt>대여소</dt>
                <dd>
                  {d.station_name} ({d.station_id})
                </dd>
              </div>
              <div>
                <dt>요청자</dt>
                <dd>
                  {d.requester.display_name} ({d.requester.login_id})
                </dd>
              </div>
              <div>
                <dt>요청 시각</dt>
                <dd>{d.created_at}</dd>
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
                <dt>점검 사유</dt>
                <dd className="pre">{d.reason}</dd>
              </div>
              <div>
                <dt>상태</dt>
                <dd>
                  <StatusBadge status={d.status} name={d.status_name} /> <span className="muted">버전 {d.version}</span>
                </dd>
              </div>
              <div>
                <dt>처리 결과 · 재배치 수량</dt>
                <dd className="pre">
                  {d.result_note ?? '-'} · {d.relocation_qty == null ? '-' : `${num(d.relocation_qty)}대`}
                </dd>
              </div>
              <div>
                <dt>처리자 · 처리 시각</dt>
                <dd>
                  {d.handled_by_name ?? '-'} · {d.handled_at ?? '-'}
                </dd>
              </div>
            </dl>
          </section>

          <section className="drawer-section">
            <h3 className="sub-title">상태 변경</h3>
            {!canUpdate ? (
              <p className="muted">상태 변경 권한이 없습니다.</p>
            ) : transitions.length === 0 ? (
              <p className="muted">더 이상 변경할 수 있는 상태가 없습니다.</p>
            ) : (
              <form className="form" onSubmit={(e) => e.preventDefault()} noValidate>
                {formError && <Notice kind="error">{formError}</Notice>}
                <Field label="처리 사유 (완료·보류 시 필수)" htmlFor="in-reason" error={errors.reason}>
                  <textarea
                    id="in-reason"
                    rows={3}
                    maxLength={1000}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    aria-invalid={!!errors.reason}
                    aria-describedby={errors.reason ? 'in-reason-error' : undefined}
                    placeholder="현장 확인 결과 또는 보류 사유"
                  />
                </Field>
                <Field label="재배치 수량 (선택)" htmlFor="in-qty" error={errors.relocation_qty}>
                  <input id="in-qty" type="number" min={0} step={1} className="input-narrow" value={qty} onChange={(e) => setQty(e.target.value)} />
                </Field>
                <div className="button-row">
                  {transitions.map((t) => (
                    <button key={t} type="button" className={`btn ${t === 'ON_HOLD' ? 'btn-ghost' : 'btn-primary'}`} disabled={!!busy} onClick={() => void transition(t)}>
                      {busy === t ? '처리 중…' : TRANSITION_LABEL[t] ?? STATUS_NAMES[t] ?? t}
                    </button>
                  ))}
                </div>
              </form>
            )}
          </section>

          <section className="drawer-section">
            <h3 className="sub-title">처리 이력</h3>
            <InspectionLogTable logs={d.logs ?? []} />
          </section>
        </>
      )}
    </Drawer>
  )
}
