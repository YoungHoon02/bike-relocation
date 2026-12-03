import { useEffect, useState, type FormEvent } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { ROLE_OPTIONS, SIGNUP_SOURCE, buildQuery, label } from '../../shared/format'
import { useQuery, useScrollRestore } from '../../shared/hooks'
import { AccountFacts, ProfileForm } from '../../shared/ProfileForm'
import type { LogEntry, Paged, Role, User } from '../../shared/types'
import { Drawer, EmptyState, ErrorState, Loading, Notice, PageHeader, Pagination } from '../../shared/ui'

const SIZE = 20

export function useRoles() {
  const { can } = useAuth()
  const roles = useQuery(() => api<{ items: Role[] }>('/api/admin/roles/list'), [], can('permissions', 'VIEW'))
  return roles.data?.items ?? ROLE_OPTIONS
}

export default function MembersPage() {
  const { can } = useAuth()
  const location = useLocation()
  const [sp, setSp] = useSearchParams()
  const q = sp.get('q') ?? ''
  const role = sp.get('role') ?? ''
  const active = sp.get('active') ?? ''
  const page = Math.max(1, Number(sp.get('page')) || 1)
  const detailId = sp.get('detail')
  const [qInput, setQInput] = useState(q)
  const created = (location.state as { created?: string } | null)?.created

  useEffect(() => setQInput(q), [q])

  const list = useQuery(
    () =>
      api<Paged<User>>('/api/admin/members/list', {
        q: q || null,
        role_code: role || null,
        is_active: active === '' ? null : active === 'true',
        page,
        size: SIZE,
      }),
    [q, role, active, page],
  )
  useScrollRestore(!!list.data && !list.loading)

  const update = (patch: Record<string, string | number | null>) => {
    const next = { q, role, active, page: 1 as number | null, ...patch }
    setSp(buildQuery({ ...next, page: next.page === 1 ? null : next.page }))
  }

  const searchParamsWithout = (key: string) => {
    const next = new URLSearchParams(sp)
    next.delete(key)
    return next
  }

  const openDetail = (id: number) => {
    const next = new URLSearchParams(sp)
    next.set('detail', String(id))
    setSp(next)
  }

  const closeDetail = () => setSp(searchParamsWithout('detail'))

  const onSearch = (e: FormEvent) => {
    e.preventDefault()
    update({ q: qInput.trim() })
  }

  return (
    <>
      <PageHeader title="회원 관리">
        {can('members', 'CREATE') && (
          <Link to="/members/new" state={{ back: location.search }} className="btn btn-primary btn-sm">
            신규 회원 등록
          </Link>
        )}
      </PageHeader>
      {created && <Notice kind="success">{created} 회원을 등록했습니다.</Notice>}
      <section className="card filter-card" aria-label="검색 조건">
        <div className="filter-row">
          <form className="filter" onSubmit={onSearch} role="search">
            <label htmlFor="mb-q">아이디·표시 이름</label>
            <div className="input-group">
              <input id="mb-q" type="search" value={qInput} onChange={(e) => setQInput(e.target.value)} />
              <button type="submit" className="btn btn-primary btn-sm">
                검색
              </button>
            </div>
          </form>
          <div className="filter">
            <label htmlFor="mb-role">역할</label>
            <select id="mb-role" value={role} onChange={(e) => update({ role: e.target.value })}>
              <option value="">전체</option>
              {ROLE_OPTIONS.map((r) => (
                <option key={r.code} value={r.code}>
                  {r.name}
                </option>
              ))}
            </select>
          </div>
          <div className="filter">
            <label htmlFor="mb-active">상태</label>
            <select id="mb-active" value={active} onChange={(e) => update({ active: e.target.value })}>
              <option value="">전체</option>
              <option value="true">활성</option>
              <option value="false">비활성</option>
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
                  <th scope="col">아이디</th>
                  <th scope="col">표시 이름</th>
                  <th scope="col">이메일</th>
                  <th scope="col">역할</th>
                  <th scope="col">상태</th>
                  <th scope="col">가입일</th>
                  <th scope="col">등록 경로</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((u) => (
                  <tr key={u.id} className={String(u.id) === detailId ? 'row-selected' : undefined}>
                    <td>
                      <button type="button" className="link-button" onClick={() => openDetail(u.id)}>
                        {u.login_id}
                      </button>
                    </td>
                    <td>{u.display_name}</td>
                    <td>{u.email}</td>
                    <td>{u.role.name}</td>
                    <td>
                      <span className={`badge ${u.is_active ? 'badge-on' : 'badge-off'}`}>{u.is_active ? '활성' : '비활성'}</span>
                    </td>
                    <td>{u.created_at}</td>
                    <td>{SIGNUP_SOURCE[u.signup_source] ?? u.signup_source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={list.data.total} onChange={(p) => update({ page: p })} />
        </section>
      )}

      {detailId && <MemberDrawer id={Number(detailId)} onClose={closeDetail} onChanged={list.reload} />}
    </>
  )
}

type MemberDetail = User & { logs?: LogEntry[] }

function MemberDrawer({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { can, user: me } = useAuth()
  const roles = useRoles()
  const detail = useQuery(() => api<MemberDetail>('/api/admin/members/detail', { id }), [id])
  const [msg, setMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)
  const [roleCode, setRoleCode] = useState('')
  const [busy, setBusy] = useState(false)
  const canUpdate = can('members', 'UPDATE')
  const canRole = can('permissions', 'UPDATE')
  const d = detail.data

  useEffect(() => {
    if (d) setRoleCode(d.role.code)
  }, [d])

  const run = async (fn: () => Promise<unknown>, success: string) => {
    setBusy(true)
    setMsg(null)
    try {
      await fn()
      setMsg({ kind: 'success', text: success })
      detail.reload()
      onChanged()
    } catch (e) {
      const err = toApiError(e)
      setMsg({ kind: 'error', text: err.status === 403 ? `접근 권한이 없습니다. ${err.message}` : err.message })
      if (err.status === 404) onChanged()
    } finally {
      setBusy(false)
    }
  }

  const manageableRoles = roles.filter((r) => r.manageable !== false && (me ? r.level > me.role.level : true))

  return (
    <Drawer title="회원 상세" onClose={onClose}>
      {detail.error ? (
        <ErrorState error={detail.error} onRetry={detail.reload} />
      ) : !d ? (
        <Loading />
      ) : (
        <>
          {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
          <section className="drawer-section">
            <h3 className="sub-title">기본 정보</h3>
            <AccountFacts user={d} />
            <dl className="kv">
              <div>
                <dt>표시 이름</dt>
                <dd>{d.display_name}</dd>
              </div>
              <div>
                <dt>이메일</dt>
                <dd>{d.email}</dd>
              </div>
              <div>
                <dt>휴대전화 번호</dt>
                <dd>{d.phone ?? '-'}</dd>
              </div>
            </dl>
          </section>

          <section className="drawer-section">
            <h3 className="sub-title">정보 수정</h3>
            <ProfileForm
              idPrefix="mbf"
              user={d}
              canEdit={canUpdate}
              onSave={async (v) => {
                const updated = await api<User>('/api/admin/members/update', { id: d.id, ...v })
                detail.reload()
                onChanged()
                return updated
              }}
            />
          </section>

          <section className="drawer-section">
            <h3 className="sub-title">상태 · 역할</h3>
            <div className="button-row">
              <button
                type="button"
                className={`btn ${d.is_active ? 'btn-danger' : 'btn-primary'}`}
                disabled={!canUpdate || busy}
                onClick={() =>
                  void run(
                    () => api('/api/admin/members/status', { id: d.id, is_active: !d.is_active }),
                    d.is_active ? '계정을 비활성화했습니다. 해당 회원의 로그인 세션이 종료됩니다.' : '계정을 활성화했습니다.',
                  )
                }
              >
                {d.is_active ? '비활성화' : '활성화'}
              </button>
            </div>
            <div className="inline-form">
              <label htmlFor="mb-role-change">역할</label>
              <select id="mb-role-change" value={roleCode} onChange={(e) => setRoleCode(e.target.value)} disabled={!canRole || busy}>
                {!manageableRoles.some((r) => r.code === d.role.code) && <option value={d.role.code}>{d.role.name}</option>}
                {manageableRoles.map((r) => (
                  <option key={r.code} value={r.code}>
                    {r.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                disabled={!canRole || busy || roleCode === d.role.code}
                onClick={() => void run(() => api('/api/admin/members/role', { id: d.id, role_code: roleCode }), '역할을 변경했습니다.')}
              >
                역할 변경
              </button>
            </div>
            {!canRole && <p className="muted">역할 변경은 권한·메뉴 관리 수정 권한이 필요합니다.</p>}
          </section>

          <section className="drawer-section">
            <h3 className="sub-title">등록·상태 변경 기록</h3>
            {!d.logs?.length ? (
              <p className="muted">기록이 없습니다.</p>
            ) : (
              <div className="table-wrap">
                <table className="table table-compact">
                  <thead>
                    <tr>
                      <th scope="col">시각</th>
                      <th scope="col">작업</th>
                      <th scope="col">작업자</th>
                      <th scope="col">내용</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.logs.map((l, i) => (
                      <tr key={l.id ?? i}>
                        <td>{l.created_at}</td>
                        <td>{label(l.action)}</td>
                        <td>{label(l.actor_name ?? l.actor)}</td>
                        <td>{label(l.detail)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </Drawer>
  )
}
