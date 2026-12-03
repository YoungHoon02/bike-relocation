import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { fromLocalInput, num } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import { EmptyState, ErrorState, Loading, Notice, PageHeader, Pagination } from '../../shared/ui'

interface FilterDef {
  field: string
  label: string
  type: 'exact' | 'partial' | 'range'
}

interface RawFile {
  file_kind: string
  file_name: string
  row_count: number
  error_count: number
  loaded_at: string
  date_field: string | string[]
  filters: FilterDef[]
}

interface QueryResponse {
  file_kind: string
  total: number
  page: number
  size: number
  columns: string[]
  items: Record<string, unknown>[]
}

type FilterValue = string | { min: number | null; max: number | null } | null

const SIZE = 50
const EVENT_DATE_FIELDS = ['event_at', 'updated_at']
const DATE_FIELD_NAMES: Record<string, string> = { loaded_at: '적재일', event_at: '발생 시각', updated_at: '수정 시각' }

// 서버는 기본 날짜 필드 하나만 알려줄 수 있어 명세상 이벤트 파일의 선택지(event_at·updated_at)를 보충한다.
function dateFieldOptions(f: RawFile): string[] {
  const base = Array.isArray(f.date_field) ? f.date_field : [f.date_field]
  const extra = f.file_kind === 'checkouts' || f.file_kind === 'returns' ? EVENT_DATE_FIELDS : []
  return [...new Set([...base, ...extra].filter(Boolean))]
}

function emptyQuery(file: RawFile, dateField: string) {
  return { file_kind: file.file_kind, date_field: dateField || null, date_from: null, date_to: null, filters: Object.fromEntries(file.filters.map((f) => [f.field, null])) }
}

export default function RawDataPage() {
  const files = useQuery(() => api<{ items: RawFile[] }>('/api/admin/raw/files'), [])
  const [sp, setSp] = useSearchParams()
  const items = files.data?.items ?? []
  const active = items.find((f) => f.file_kind === sp.get('file')) ?? items[0]

  return (
    <>
      <PageHeader title="별도 데이터 관리" />
      {files.error ? (
        <ErrorState error={files.error} onRetry={files.reload} />
      ) : !files.data ? (
        <Loading />
      ) : items.length === 0 ? (
        <EmptyState text="적재된 원본 파일이 없습니다" />
      ) : (
        <>
          <div className="tabs" role="tablist" aria-label="원본 파일">
            {items.map((f) => (
              <button
                key={f.file_kind}
                type="button"
                role="tab"
                id={`raw-tab-${f.file_kind}`}
                aria-selected={active?.file_kind === f.file_kind}
                aria-controls="raw-panel"
                className="tab"
                onClick={() => setSp({ file: f.file_kind })}
              >
                {f.file_name}
              </button>
            ))}
          </div>
          {active && (
            <div role="tabpanel" id="raw-panel" aria-labelledby={`raw-tab-${active.file_kind}`}>
              <RawQuery key={active.file_kind} file={active} />
            </div>
          )}
        </>
      )}
    </>
  )
}

function RawQuery({ file }: { file: RawFile }) {
  const dateOptions = dateFieldOptions(file)
  const [dateField, setDateField] = useState(dateOptions[0] ?? '')
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')
  const [values, setValues] = useState<Record<string, FilterValue>>({})
  const [page, setPage] = useState(1)
  const [query, setQuery] = useState<Record<string, unknown>>(() => emptyQuery(file, dateOptions[0] ?? ''))
  const [formError, setFormError] = useState('')

  const build = () => {
    const filters: Record<string, FilterValue> = {}
    for (const f of file.filters) {
      const v = values[f.field]
      if (f.type === 'range') {
        const r = v && typeof v === 'object' ? v : null
        filters[f.field] = r && (r.min != null || r.max != null) ? r : null
      } else {
        filters[f.field] = typeof v === 'string' && v.trim() ? v.trim() : null
      }
    }
    return { file_kind: file.file_kind, date_field: dateField || null, date_from: fromLocalInput(from), date_to: fromLocalInput(to), filters }
  }

  const result = useQuery(() => api<QueryResponse>('/api/admin/raw/query', { ...query, page, size: SIZE }), [query, page])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    setFormError('')
    if (from && to && fromLocalInput(from)! >= fromLocalInput(to)!) {
      setFormError('시작 시각은 종료 시각보다 앞서야 합니다.')
      return
    }
    for (const f of file.filters) {
      const v = values[f.field]
      if (f.type === 'range' && v && typeof v === 'object' && v.min != null && v.max != null && v.min > v.max) {
        setFormError(`${f.label}의 최솟값이 최댓값보다 큽니다.`)
        return
      }
    }
    setPage(1)
    setQuery(build())
  }

  const reset = () => {
    setFrom('')
    setTo('')
    setValues({})
    setFormError('')
    setPage(1)
    setQuery(emptyQuery(file, dateField))
  }

  const setRange = (field: string, key: 'min' | 'max', raw: string) => {
    setValues((s) => {
      const cur = s[field] && typeof s[field] === 'object' ? (s[field] as { min: number | null; max: number | null }) : { min: null, max: null }
      return { ...s, [field]: { ...cur, [key]: raw === '' ? null : Number(raw) } }
    })
  }

  const data = result.data

  return (
    <section className="card">
      <p className="muted">
        {file.file_name} · 정상 {num(file.row_count)}행 · 오류 {num(file.error_count)}행 · 적재 {file.loaded_at}
      </p>
      <form className="form" onSubmit={submit}>
        {formError && <Notice kind="error">{formError}</Notice>}
        <div className="filter-row">
          <div className="filter">
            <label htmlFor="raw-date-field">날짜 기준</label>
            <select id="raw-date-field" value={dateField} onChange={(e) => setDateField(e.target.value)}>
              {dateOptions.map((d) => (
                <option key={d} value={d}>
                  {DATE_FIELD_NAMES[d] ? `${DATE_FIELD_NAMES[d]} (${d})` : d}
                </option>
              ))}
            </select>
          </div>
          <div className="filter">
            <label htmlFor="raw-from">시작 (이상)</label>
            <input id="raw-from" type="datetime-local" step={60} value={from} onChange={(e) => setFrom(e.target.value)} />
          </div>
          <div className="filter">
            <label htmlFor="raw-to">종료 (미만)</label>
            <input id="raw-to" type="datetime-local" step={60} value={to} onChange={(e) => setTo(e.target.value)} />
          </div>
        </div>
        {file.filters.length > 0 && (
          <div className="filter-row">
            {file.filters.map((f) =>
              f.type === 'range' ? (
                <fieldset key={f.field} className="filter filter-range">
                  <legend>
                    {f.label} <span className="muted">(범위)</span>
                  </legend>
                  <div className="input-group">
                    <input
                      type="number"
                      step="any"
                      aria-label={`${f.label} 최솟값`}
                      placeholder="최소"
                      value={(values[f.field] as { min: number | null } | undefined)?.min ?? ''}
                      onChange={(e) => setRange(f.field, 'min', e.target.value)}
                    />
                    <span aria-hidden="true">~</span>
                    <input
                      type="number"
                      step="any"
                      aria-label={`${f.label} 최댓값`}
                      placeholder="최대"
                      value={(values[f.field] as { max: number | null } | undefined)?.max ?? ''}
                      onChange={(e) => setRange(f.field, 'max', e.target.value)}
                    />
                  </div>
                </fieldset>
              ) : (
                <div key={f.field} className="filter">
                  <label htmlFor={`raw-f-${f.field}`}>
                    {f.label} <span className="muted">({f.type === 'exact' ? '일치' : '부분 일치'})</span>
                  </label>
                  <input
                    id={`raw-f-${f.field}`}
                    value={typeof values[f.field] === 'string' ? (values[f.field] as string) : ''}
                    onChange={(e) => setValues((s) => ({ ...s, [f.field]: e.target.value }))}
                  />
                </div>
              ),
            )}
          </div>
        )}
        <div className="button-row">
          <button type="submit" className="btn btn-primary">
            조회
          </button>
          <button type="button" className="btn btn-ghost" onClick={reset}>
            조건 초기화
          </button>
        </div>
      </form>

      {result.error ? (
        <ErrorState error={result.error} onRetry={result.reload} />
      ) : !data ? (
        <Loading />
      ) : data.items.length === 0 ? (
        <EmptyState />
      ) : (
        <div aria-busy={result.loading}>
          <div className="table-wrap">
            <table className="table table-compact">
              <thead>
                <tr>
                  {data.columns.map((c) => (
                    <th key={c} scope="col">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.items.map((r, i) => (
                  <tr key={String(r.row_no ?? i)}>
                    {data.columns.map((c) => (
                      <td key={c}>{r[c] == null ? '' : String(r[c])}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={data.total} onChange={setPage} />
        </div>
      )}
    </section>
  )
}
