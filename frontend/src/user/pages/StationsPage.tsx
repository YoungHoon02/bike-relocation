import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../../shared/api'
import { buildQuery, num, signClass, signed } from '../../shared/format'
import { useQuery, useScrollRestore } from '../../shared/hooks'
import type { Meta, Paged, SavedFilterValue, StationRow } from '../../shared/types'
import { CandidateBadge, EmptyState, ErrorState, Loading, MetaBar, NoResultState, Notice, PageHeader, Pagination } from '../../shared/ui'
import FavoriteButton, { useFavoriteAccess } from '../components/FavoriteButton'
import { CandidateToggle, PeriodSelect, RegionSelect } from '../components/Filters'
import SavedFilters from '../components/SavedFilters'
import { usePeriods } from '../periods'
import { stationLink } from './DashboardPage'

const SIZE = 20
const SORTS: { key: string; label: string; numeric: boolean }[] = [
  { key: 'station_id', label: '대여소 ID', numeric: false },
  { key: 'station_name', label: '대여소명', numeric: false },
  { key: 'capacity', label: '거치 용량', numeric: true },
  { key: 'checkout_count', label: '대여', numeric: true },
  { key: 'return_count', label: '반납', numeric: true },
  { key: 'net_outflow_count', label: '순유출', numeric: true },
]

type ListResponse = Paged<StationRow> & { meta: Meta }

export default function StationsPage() {
  const [sp, setSp] = useSearchParams()
  const periods = usePeriods()
  const fav = useFavoriteAccess()
  const period = sp.get('period') || periods.data?.items[0]?.period_start || ''
  const region = sp.get('region') ?? ''
  const q = sp.get('q') ?? ''
  const candidate = sp.get('candidate') === '1'
  const sort = sp.get('sort') || 'net_outflow_count'
  const order = sp.get('order') === 'asc' ? 'asc' : 'desc'
  const page = Math.max(1, Number(sp.get('page')) || 1)
  const [qInput, setQInput] = useState(q)
  const [favError, setFavError] = useState('')

  useEffect(() => setQInput(q), [q])

  const list = useQuery(
    () =>
      api<ListResponse>('/api/stations/list', {
        period_start: period,
        region_id: region || null,
        station_id: null,
        q: q || null,
        candidate_only: candidate,
        sort,
        order,
        page,
        size: SIZE,
      }),
    [period, region, q, candidate, sort, order, page],
    !!period,
  )

  const favorites = useQuery(
    () => api<{ items: { station_id: string }[] }>('/api/favorites/list', { period_start: period }),
    [period],
    fav.enabled && !!period,
  )
  const favSet = useMemo(() => new Set(favorites.data?.items.map((f) => f.station_id)), [favorites.data])

  useScrollRestore(!!list.data && !list.loading)

  const update = (patch: Record<string, string | number | boolean | null>, resetPage = true) => {
    const next = { period, region, q, candidate, sort, order, page: resetPage ? 1 : page, ...patch }
    setSp(buildQuery({ ...next, page: next.page === 1 ? null : next.page }))
  }

  const onSearch = (e: FormEvent) => {
    e.preventDefault()
    update({ q: qInput.trim() })
  }

  const toggleSort = (key: string) => {
    const def = SORTS.find((s) => s.key === key)?.numeric ? 'desc' : 'asc'
    update({ sort: key, order: sort === key ? (order === 'desc' ? 'asc' : 'desc') : def })
  }

  const loadSaved = (f: SavedFilterValue) =>
    update({
      period: f.period_start || period,
      region: f.region_id ?? '',
      q: f.q ?? '',
      candidate: !!f.candidate_only,
      sort: f.sort || 'net_outflow_count',
      order: f.order === 'asc' ? 'asc' : 'desc',
    })

  if (periods.loading && !periods.data) return <Loading />
  if (periods.error) return <ErrorState error={periods.error} onRetry={periods.reload} />
  if (!periods.data?.has_any_result || periods.data.items.length === 0)
    return (
      <>
        <PageHeader title="대여소 목록" />
        <NoResultState />
      </>
    )

  const data = list.data

  return (
    <>
      <PageHeader title="대여소 목록" />
      <section className="card filter-card" aria-label="조회 조건">
        <div className="filter-row">
          <PeriodSelect id="st-period" periods={periods.data.items} value={period} onChange={(v) => update({ period: v })} />
          <RegionSelect id="st-region" period={period} value={region} onChange={(v) => update({ region: v })} />
          <form className="filter" onSubmit={onSearch} role="search">
            <label htmlFor="st-q">대여소 ID·이름 검색</label>
            <div className="input-group">
              <input id="st-q" type="search" value={qInput} onChange={(e) => setQInput(e.target.value)} placeholder="예: 마곡, 01167" />
              <button type="submit" className="btn btn-primary btn-sm">
                검색
              </button>
            </div>
          </form>
          <div className="filter">
            <label htmlFor="st-sort">정렬</label>
            <div className="input-group">
              <select id="st-sort" value={sort} onChange={(e) => update({ sort: e.target.value })}>
                {SORTS.map((s) => (
                  <option key={s.key} value={s.key}>
                    {s.label}
                  </option>
                ))}
              </select>
              <select aria-label="정렬 방향" value={order} onChange={(e) => update({ order: e.target.value })}>
                <option value="desc">내림차순</option>
                <option value="asc">오름차순</option>
              </select>
            </div>
          </div>
          <CandidateToggle id="st-candidate" checked={candidate} onChange={(v) => update({ candidate: v })} />
        </div>
        <SavedFilters
          current={{ period_start: period, region_id: region || null, station_id: null, q: q || null, candidate_only: candidate, sort, order }}
          onLoad={loadSaved}
        />
      </section>

      {favError && <Notice kind="error">{favError}</Notice>}

      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : !data ? (
        <Loading />
      ) : !data.meta.has_any_result ? (
        <NoResultState />
      ) : (
        <div aria-busy={list.loading}>
          <MetaBar meta={data.meta} />
          {!data.meta.has_period_result || data.items.length === 0 ? (
            <EmptyState />
          ) : (
            <section className="card">
              <div className="table-wrap">
                <table className="table">
                  <thead>
                    <tr>
                      {fav.enabled && (
                        <th scope="col">
                          <span className="sr-only">관심</span>
                        </th>
                      )}
                      {SORTS.map((s) => (
                        <th
                          key={s.key}
                          scope="col"
                          className={s.numeric ? 'num' : undefined}
                          aria-sort={sort === s.key ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}
                        >
                          <button type="button" className="sort-btn" onClick={() => toggleSort(s.key)}>
                            {s.label}
                            <span aria-hidden="true">{sort === s.key ? (order === 'asc' ? ' ▲' : ' ▼') : ''}</span>
                          </button>
                        </th>
                      ))}
                      <th scope="col">권역</th>
                      <th scope="col">후보</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((r) => (
                      <tr key={r.station_id}>
                        {fav.enabled && (
                          <td>
                            <FavoriteButton
                              stationId={r.station_id}
                              stationName={r.station_name}
                              active={favSet.has(r.station_id)}
                              onChanged={() => {
                                setFavError('')
                                favorites.reload()
                              }}
                              onError={setFavError}
                            />
                          </td>
                        )}
                        <td>{r.station_id}</td>
                        <td>
                          <Link to={stationLink(r.station_id, period, region)} state={{ fromList: true }}>
                            {r.station_name}
                          </Link>
                        </td>
                        <td className="num">{num(r.capacity)}</td>
                        <td className="num">{num(r.checkout_count)}</td>
                        <td className="num">{num(r.return_count)}</td>
                        <td className={`num ${signClass(r.net_outflow_count)}`}>{signed(r.net_outflow_count)}</td>
                        <td>{r.region_name}</td>
                        <td>{r.is_candidate && <CandidateBadge />}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <Pagination page={page} size={SIZE} total={data.total} onChange={(p) => update({ page: p }, false)} />
            </section>
          )}
        </div>
      )}
    </>
  )
}
