import { useEffect, useState, type FormEvent } from 'react'
import { ApiError, api, download, toApiError, upload, type RowError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { hourLabel, hourStarts, num, signClass, signed } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { Meta, Paged } from '../../shared/types'
import { EmptyState, ErrorState, Loading, MetaBar, NoResultState, Notice, PageHeader, Pagination, RowErrorTable } from '../../shared/ui'

interface ResultType {
  code: string
  name: string
  pins: string[]
}

interface Preview {
  upload_id: number
  status: string
  file_name: string
  uploaded_at: string
  period_start: string | null
  period_end: string | null
  total_rows: number
  head: Record<string, unknown>[]
  errors: RowError[]
  can_apply: boolean
  same_as_current: boolean
}

interface CurrentFile {
  result_type: string
  pin_name: string
  period_start: string
  period_end: string
  file_name: string
  uploaded_at: string
  row_count: number
  upload_id: number
}

interface ApplyResult {
  status: 'APPLIED' | 'SAME_CONTENT' | 'STALE'
  message: string
}

const APPLY_TEXT: Record<string, { kind: 'success' | 'info' | 'warn'; text: string }> = {
  APPLIED: { kind: 'success', text: '반영되었습니다. 대시보드와 목록이 새 결과로 바뀝니다.' },
  SAME_CONTENT: { kind: 'info', text: '이미 반영됨 · 같은 내용이라 기존 집계 행을 재사용하고 현재 파일 정보만 갱신했습니다.' },
  STALE: { kind: 'warn', text: '더 최신 업로드가 이미 반영되어 현재 결과를 유지합니다.' },
}

export default function ResultsPage() {
  const { can } = useAuth()
  const options = useQuery(() => api<{ result_types: ResultType[] }>('/api/admin/results/options'), [])
  const current = useQuery(() => api<{ items: CurrentFile[] }>('/api/admin/results/current', {}), [])
  const [resultType, setResultType] = useState('')
  const [pin, setPin] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [fileError, setFileError] = useState('')
  const [preview, setPreview] = useState<Preview | null>(null)
  const [previewError, setPreviewError] = useState<ApiError | null>(null)
  const [applyResult, setApplyResult] = useState<ApplyResult | null>(null)
  const [applyError, setApplyError] = useState<ApiError | null>(null)
  const [busy, setBusy] = useState<'' | 'preview' | 'apply' | 'csv'>('')
  const canApply = can('results', 'APPLY')
  const canDownload = can('results', 'DOWNLOAD')

  const types = options.data?.result_types ?? []
  useEffect(() => {
    if (!resultType && types.length) {
      setResultType(types[0].code)
      setPin(types[0].pins[0] ?? '')
    }
  }, [types, resultType])

  const resetResult = () => {
    setPreview(null)
    setPreviewError(null)
    setApplyResult(null)
    setApplyError(null)
  }

  const onPreview = async (e: FormEvent) => {
    e.preventDefault()
    resetResult()
    setFileError('')
    if (!file) {
      setFileError('업로드할 Excel 파일을 선택하세요.')
      return
    }
    if (!file.name.toLowerCase().endsWith('.xlsx')) {
      setFileError('.xlsx 파일만 업로드할 수 있습니다.')
      return
    }
    const form = new FormData()
    form.append('file', file)
    form.append('result_type', resultType)
    form.append('pin_name', pin)
    setBusy('preview')
    try {
      setPreview(await upload<Preview>('/api/admin/results/preview', form))
    } catch (err) {
      setPreviewError(toApiError(err))
    } finally {
      setBusy('')
    }
  }

  const onApply = async () => {
    if (!preview) return
    setApplyError(null)
    setApplyResult(null)
    setBusy('apply')
    try {
      setApplyResult(await api<ApplyResult>('/api/admin/results/apply', { upload_id: preview.upload_id }))
      current.reload()
    } catch (err) {
      setApplyError(toApiError(err))
    } finally {
      setBusy('')
    }
  }

  const downloadErrors = async (uploadId: number) => {
    setBusy('csv')
    try {
      await download('/api/admin/results/errors-csv', { upload_id: uploadId }, `upload_${uploadId}_errors.csv`)
    } catch (err) {
      setPreviewError(toApiError(err))
    } finally {
      setBusy('')
    }
  }

  const selectedType = types.find((t) => t.code === resultType)
  const errorUploadId = preview?.errors.length ? preview.upload_id : typeof previewError?.body.upload_id === 'number' ? (previewError.body.upload_id as number) : null
  const applied = applyResult?.status === 'APPLIED' || applyResult?.status === 'SAME_CONTENT'

  return (
    <>
      <PageHeader title="전처리 결과 관리" />

      {canApply && (
        <section className="card" aria-labelledby="upload-title">
          <h2 id="upload-title" className="card-title">
            결과 Excel 업로드
          </h2>
          {options.error ? (
            <ErrorState error={options.error} onRetry={options.reload} />
          ) : !options.data ? (
            <Loading />
          ) : (
            <form className="filter-row" onSubmit={onPreview}>
              <div className="filter">
                <label htmlFor="rs-type">결과 종류</label>
                <select
                  id="rs-type"
                  value={resultType}
                  onChange={(e) => {
                    setResultType(e.target.value)
                    setPin(types.find((t) => t.code === e.target.value)?.pins[0] ?? '')
                    resetResult()
                  }}
                >
                  {types.map((t) => (
                    <option key={t.code} value={t.code}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="filter">
                <label htmlFor="rs-pin">출력 Pin</label>
                <select
                  id="rs-pin"
                  value={pin}
                  onChange={(e) => {
                    setPin(e.target.value)
                    resetResult()
                  }}
                >
                  {selectedType?.pins.map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </select>
              </div>
              <div className={`filter${fileError ? ' field-invalid' : ''}`}>
                <label htmlFor="rs-file">결과 파일 (.xlsx)</label>
                <input
                  id="rs-file"
                  type="file"
                  accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] ?? null)
                    setFileError('')
                    resetResult()
                  }}
                  aria-invalid={!!fileError}
                  aria-describedby={fileError ? 'rs-file-error' : undefined}
                />
                {fileError && (
                  <p className="field-error" id="rs-file-error" role="alert">
                    {fileError}
                  </p>
                )}
              </div>
              <div className="filter filter-end">
                <button type="submit" className="btn btn-primary" disabled={busy !== ''}>
                  {busy === 'preview' ? '검증 중…' : '미리보기'}
                </button>
              </div>
            </form>
          )}
          <p className="muted">기준 기간은 서버가 파일에서 읽습니다. 미리보기는 현재 결과를 바꾸지 않습니다.</p>

          {previewError && <FileErrorView error={previewError} />}
          {errorUploadId != null && canDownload && (
            <button type="button" className="btn btn-ghost btn-sm" disabled={busy !== ''} onClick={() => void downloadErrors(errorUploadId)}>
              오류 행 CSV 다운로드
            </button>
          )}

          {preview && (
            <div className="preview">
              <dl className="meta-bar">
                <div>
                  <dt>파일</dt>
                  <dd>{preview.file_name}</dd>
                </div>
                <div>
                  <dt>파일의 기준 기간</dt>
                  <dd>{preview.period_start && preview.period_end ? `${preview.period_start} ~ ${preview.period_end}` : '-'}</dd>
                </div>
                <div>
                  <dt>전체 행</dt>
                  <dd>{num(preview.total_rows)}행</dd>
                </div>
                <div>
                  <dt>업로드 시각</dt>
                  <dd>{preview.uploaded_at}</dd>
                </div>
                <div>
                  <dt>오류</dt>
                  <dd>{num(preview.errors.length)}건</dd>
                </div>
              </dl>
              {preview.same_as_current && <Notice>현재 결과와 같은 내용입니다. 반영하면 ‘이미 반영됨’으로 처리됩니다.</Notice>}
              {preview.errors.length > 0 && (
                <>
                  <Notice kind="error">오류가 있어 반영할 수 없습니다. 행 번호와 사유를 확인해 파일을 고친 뒤 다시 업로드하세요.</Notice>
                  <RowErrorTable errors={preview.errors} />
                </>
              )}
              <h3 className="sub-title">처음 10행</h3>
              <DataTable rows={preview.head.slice(0, 10)} />
              <div className="button-row">
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={!preview.can_apply || preview.errors.length > 0 || busy !== '' || applied}
                  onClick={() => void onApply()}
                >
                  {busy === 'apply' ? '반영 중…' : '반영'}
                </button>
              </div>
              {applyResult && (
                <Notice kind={APPLY_TEXT[applyResult.status]?.kind ?? 'info'}>
                  <strong>{APPLY_TEXT[applyResult.status]?.text ?? applyResult.status}</strong>
                  {applyResult.message && <span className="block">{applyResult.message}</span>}
                </Notice>
              )}
              {applyError && <FileErrorView error={applyError} />}
            </div>
          )}
        </section>
      )}

      <section className="card" aria-labelledby="current-title">
        <h2 id="current-title" className="card-title">
          현재 결과 파일
        </h2>
        {current.error ? (
          <ErrorState error={current.error} onRetry={current.reload} />
        ) : !current.data ? (
          <Loading />
        ) : current.data.items.length === 0 ? (
          <NoResultState />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">결과 종류 · Pin</th>
                  <th scope="col">파일명</th>
                  <th scope="col">기준 기간</th>
                  <th scope="col">업로드 시각</th>
                  <th scope="col" className="num">행 수</th>
                </tr>
              </thead>
              <tbody>
                {current.data.items.map((c) => (
                  <tr key={`${c.result_type}-${c.pin_name}-${c.period_start}`}>
                    <td>
                      {c.result_type} · {c.pin_name}
                    </td>
                    <td>{c.file_name}</td>
                    <td>
                      {c.period_start} ~ {c.period_end}
                    </td>
                    <td>{c.uploaded_at}</td>
                    <td className="num">{num(c.row_count)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {current.data && current.data.items.length > 0 && <ResultRows files={current.data.items} version={current.data.items.map((c) => c.upload_id).join(',')} />}
    </>
  )
}

function FileErrorView({ error }: { error: ApiError }) {
  if (error.status === 0 || error.status >= 500) return <ErrorState error={error} />
  return (
    <Notice kind="error">
      <strong>{error.status === 403 ? '접근 권한이 없습니다' : error.message}</strong>
      <span className="block muted">
        코드 {error.code}
        {error.field && ` · 항목 ${error.field}`}
        {error.row != null && ` · ${error.row}행`}
      </span>
      {error.errors && error.errors.length > 0 && <RowErrorTable errors={error.errors} />}
    </Notice>
  )
}

function DataTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) return <p className="muted">표시할 행이 없습니다.</p>
  const cols = Object.keys(rows[0])
  return (
    <div className="table-wrap">
      <table className="table table-compact">
        <thead>
          <tr>
            {cols.map((c) => (
              <th key={c} scope="col">
                {c}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c}>{r[c] == null ? '' : String(r[c])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

interface ResultRow {
  region_id: string
  region_name: string
  station_id: string
  station_name: string
  hour_start: string
  checkout_count: number
  return_count: number
  net_outflow_count: number
  capacity: number
}

const ROW_SIZE = 50
const ROW_COLS: { key: keyof ResultRow; label: string; numeric?: boolean }[] = [
  { key: 'region_name', label: '권역' },
  { key: 'station_id', label: '대여소 ID' },
  { key: 'station_name', label: '대여소명' },
  { key: 'hour_start', label: '시간대' },
  { key: 'checkout_count', label: '대여', numeric: true },
  { key: 'return_count', label: '반납', numeric: true },
  { key: 'net_outflow_count', label: '순유출', numeric: true },
  { key: 'capacity', label: '거치 용량', numeric: true },
]

function ResultRows({ files, version }: { files: CurrentFile[]; version: string }) {
  const periods = [...new Map(files.map((f) => [f.period_start, f])).values()]
  const [period, setPeriod] = useState(periods[0].period_start)
  const [region, setRegion] = useState('')
  const [station, setStation] = useState('')
  const [q, setQ] = useState('')
  const [hour, setHour] = useState('')
  const [sort, setSort] = useState<keyof ResultRow>('station_id')
  const [order, setOrder] = useState<'asc' | 'desc'>('asc')
  const [page, setPage] = useState(1)
  const [applied, setApplied] = useState({ region: '', station: '', q: '' })
  const file = periods.find((p) => p.period_start === period) ?? periods[0]

  const rows = useQuery(
    () =>
      api<Paged<ResultRow> & { meta: Meta }>('/api/admin/results/rows', {
        period_start: period,
        region_id: applied.region || null,
        station_id: applied.station || null,
        q: applied.q || null,
        hour_start: hour || null,
        sort,
        order,
        page,
        size: ROW_SIZE,
      }),
    [period, applied, hour, sort, order, page, version],
  )

  const onFilter = (e: FormEvent) => {
    e.preventDefault()
    setApplied({ region: region.trim(), station: station.trim(), q: q.trim() })
    setPage(1)
  }

  const toggleSort = (key: keyof ResultRow) => {
    setOrder(sort === key ? (order === 'asc' ? 'desc' : 'asc') : 'asc')
    setSort(key)
    setPage(1)
  }

  return (
    <section className="card" aria-labelledby="rows-title">
      <h2 id="rows-title" className="card-title">
        반영된 결과 행
      </h2>
      <form className="filter-row" onSubmit={onFilter}>
        <div className="filter">
          <label htmlFor="rr-period">기준 기간</label>
          <select
            id="rr-period"
            value={period}
            onChange={(e) => {
              setPeriod(e.target.value)
              setHour('')
              setPage(1)
            }}
          >
            {periods.map((p) => (
              <option key={p.period_start} value={p.period_start}>
                {p.period_start} ~ {p.period_end.slice(11, 16)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter">
          <label htmlFor="rr-hour">시간대</label>
          <select
            id="rr-hour"
            value={hour}
            onChange={(e) => {
              setHour(e.target.value)
              setPage(1)
            }}
          >
            <option value="">전체</option>
            {hourStarts(file.period_start, file.period_end).map((h) => (
              <option key={h} value={h}>
                {hourLabel(h)}
              </option>
            ))}
          </select>
        </div>
        <div className="filter">
          <label htmlFor="rr-region">권역 ID</label>
          <input id="rr-region" value={region} onChange={(e) => setRegion(e.target.value)} placeholder="예: 강서구" />
        </div>
        <div className="filter">
          <label htmlFor="rr-station">대여소 ID</label>
          <input id="rr-station" value={station} onChange={(e) => setStation(e.target.value)} placeholder="예: 01167" />
        </div>
        <div className="filter">
          <label htmlFor="rr-q">검색</label>
          <input id="rr-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="대여소 ID·이름" />
        </div>
        <div className="filter filter-end">
          <button type="submit" className="btn btn-primary btn-sm">
            조회
          </button>
        </div>
      </form>
      {rows.error ? (
        <ErrorState error={rows.error} onRetry={rows.reload} />
      ) : !rows.data ? (
        <Loading />
      ) : !rows.data.meta?.has_any_result ? (
        <NoResultState />
      ) : (
        <div aria-busy={rows.loading}>
          <MetaBar meta={rows.data.meta} />
          {rows.data.items.length === 0 ? (
            <EmptyState />
          ) : (
            <>
              <div className="table-wrap">
                <table className="table table-compact">
                  <thead>
                    <tr>
                      {ROW_COLS.map((c) => (
                        <th
                          key={c.key}
                          scope="col"
                          className={c.numeric ? 'num' : undefined}
                          aria-sort={sort === c.key ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                        >
                          <button type="button" className="sort-btn" onClick={() => toggleSort(c.key)}>
                            {c.label}
                            <span aria-hidden="true">{sort === c.key ? (order === 'asc' ? ' ▲' : ' ▼') : ''}</span>
                          </button>
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.data.items.map((r) => (
                      <tr key={`${r.station_id}-${r.hour_start}`}>
                        <td>{r.region_name}</td>
                        <td>{r.station_id}</td>
                        <td>{r.station_name}</td>
                        <td>{r.hour_start}</td>
                        <td className="num">{num(r.checkout_count)}</td>
                        <td className="num">{num(r.return_count)}</td>
                        <td className={`num ${signClass(r.net_outflow_count)}`}>{signed(r.net_outflow_count)}</td>
                        <td className="num">{num(r.capacity)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} size={ROW_SIZE} total={rows.data.total} onChange={setPage} />
            </>
          )}
        </div>
      )}
    </section>
  )
}
