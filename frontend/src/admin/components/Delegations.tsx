import { useState, type FormEvent } from 'react'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { ACTIONS } from '../../shared/types'
import type { Paged, User } from '../../shared/types'
import { ACTION_NAMES, ROLE_OPTIONS, label } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import { EmptyState, ErrorState, Field, Loading, Notice } from '../../shared/ui'
import { useRoles } from '../pages/MembersPage'
import { useAdminMenus } from './MenuSettings'

interface Delegation {
  id: number
  delegate: { id: number; login_id: string; display_name: string; role: unknown }
  target_role: unknown
  menu: unknown
  scope_type: 'MENU' | 'FUNCTION'
  action: string | null
  is_active: boolean
  created_by: unknown
  created_at: string
}

const SCOPE_NAMES: Record<string, string> = { MENU: '메뉴 접근권 관리', FUNCTION: '기능 실행권 관리' }

export default function Delegations() {
  const { can } = useAuth()
  const list = useQuery(() => api<{ items: Delegation[] }>('/api/admin/delegations/list', {}), [])
  const [msg, setMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)
  const [busy, setBusy] = useState(0)
  const canUpdate = can('permissions', 'UPDATE')

  const deactivate = async (d: Delegation) => {
    setBusy(d.id)
    setMsg(null)
    try {
      await api('/api/admin/delegations/deactivate', { id: d.id })
      setMsg({ kind: 'success', text: '위임을 해제했습니다.' })
      list.reload()
    } catch (e) {
      setMsg({ kind: 'error', text: toApiError(e).message })
    } finally {
      setBusy(0)
    }
  }

  return (
    <>
      {canUpdate && (
        <CreateDelegation
          onCreated={() => {
            setMsg({ kind: 'success', text: '위임을 등록했습니다.' })
            list.reload()
          }}
        />
      )}
      <section className="card">
        <h2 className="card-title">위임 목록</h2>
        {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
        {list.error ? (
          <ErrorState error={list.error} onRetry={list.reload} />
        ) : !list.data ? (
          <Loading />
        ) : list.data.items.length === 0 ? (
          <EmptyState text="등록된 위임이 없습니다" />
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">위임받는 관리자</th>
                  <th scope="col">대상 역할</th>
                  <th scope="col">메뉴</th>
                  <th scope="col">범위</th>
                  <th scope="col">기능</th>
                  <th scope="col">상태</th>
                  <th scope="col">위임한 관리자 · 시각</th>
                  <th scope="col">
                    <span className="sr-only">해제</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((d) => (
                  <tr key={d.id}>
                    <td>
                      {d.delegate.display_name} ({d.delegate.login_id})<span className="muted block">{label(d.delegate.role)}</span>
                    </td>
                    <td>{label(d.target_role)}</td>
                    <td>{label(d.menu)}</td>
                    <td>{SCOPE_NAMES[d.scope_type] ?? d.scope_type}</td>
                    <td>{d.scope_type === 'FUNCTION' ? (d.action ? ACTION_NAMES[d.action] ?? d.action : '전체 기능') : '-'}</td>
                    <td>
                      <span className={`badge ${d.is_active ? 'badge-on' : 'badge-off'}`}>{d.is_active ? '유효' : '해제됨'}</span>
                    </td>
                    <td>
                      {label(d.created_by)}
                      <span className="muted block">{d.created_at}</span>
                    </td>
                    <td>
                      {canUpdate && d.is_active && (
                        <button type="button" className="btn btn-danger btn-sm" disabled={busy === d.id} onClick={() => void deactivate(d)}>
                          해제
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}

const ADMIN_ROLES = ['MID_ADMIN', 'ADMIN']

function CreateDelegation({ onCreated }: { onCreated: () => void }) {
  const roles = useRoles()
  const menus = useAdminMenus()
  const [q, setQ] = useState('')
  const [candidates, setCandidates] = useState<User[] | null>(null)
  const [searchError, setSearchError] = useState('')
  const [delegate, setDelegate] = useState<User | null>(null)
  const [targetRole, setTargetRole] = useState('')
  const [menuCode, setMenuCode] = useState('')
  const [scope, setScope] = useState<'MENU' | 'FUNCTION'>('MENU')
  const [action, setAction] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const search = async (e: FormEvent) => {
    e.preventDefault()
    setSearchError('')
    try {
      const res = await api<Paged<User>>('/api/admin/members/list', { q: q.trim() || null, role_code: null, is_active: true, page: 1, size: 50 })
      setCandidates(res.items.filter((u) => ADMIN_ROLES.includes(u.role.code)))
    } catch (err) {
      setCandidates(null)
      setSearchError(toApiError(err).message)
    }
  }

  const delegateLevel = delegate?.role.level ?? ROLE_OPTIONS.find((r) => r.code === delegate?.role.code)?.level ?? 0
  const targetRoles = (roles.length ? roles : ROLE_OPTIONS).filter((r) => delegate && r.level > delegateLevel)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    if (!delegate || !targetRole || !menuCode) {
      setError('위임받는 관리자, 대상 역할, 메뉴를 모두 선택하세요.')
      return
    }
    setBusy(true)
    try {
      await api('/api/admin/delegations/create', {
        delegate_user_id: delegate.id,
        target_role_code: targetRole,
        menu_code: menuCode,
        scope_type: scope,
        action: scope === 'FUNCTION' && action ? action : null,
      })
      setAction('')
      onCreated()
    } catch (err) {
      const apiErr = toApiError(err)
      setError(apiErr.status === 403 ? `접근 권한이 없습니다. ${apiErr.message}` : apiErr.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card">
      <h2 className="card-title">위임 등록</h2>
      <form className="inline-form" onSubmit={search} role="search">
        <label htmlFor="dl-q">관리자 검색</label>
        <input id="dl-q" type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="아이디·표시 이름" />
        <button type="submit" className="btn btn-ghost btn-sm">
          검색
        </button>
      </form>
      {searchError && <Notice kind="error">{searchError}</Notice>}
      <form className="form form-grid" onSubmit={submit}>
        {error && <Notice kind="error">{error}</Notice>}
        <Field label="위임받는 관리자" htmlFor="dl-delegate">
          <select
            id="dl-delegate"
            value={delegate?.id ?? ''}
            onChange={(e) => {
              setDelegate(candidates?.find((u) => String(u.id) === e.target.value) ?? null)
              setTargetRole('')
            }}
          >
            <option value="">{candidates == null ? '먼저 관리자를 검색하세요' : candidates.length ? '선택' : '검색 결과 없음 (중간·일반 관리자만 표시)'}</option>
            {candidates?.map((u) => (
              <option key={u.id} value={u.id}>
                {u.display_name} ({u.login_id}) · {u.role.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="대상 역할" htmlFor="dl-role">
          <select id="dl-role" value={targetRole} onChange={(e) => setTargetRole(e.target.value)} disabled={!delegate}>
            <option value="">선택</option>
            {targetRoles.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="메뉴" htmlFor="dl-menu">
          <select id="dl-menu" value={menuCode} onChange={(e) => setMenuCode(e.target.value)} disabled={!menus.data}>
            <option value="">{menus.error ? '메뉴 목록을 불러오지 못했습니다' : '선택'}</option>
            {menus.data?.items.map((m) => (
              <option key={m.code} value={m.code}>
                {m.name} ({m.area === 'ADMIN' ? '관리자' : '사용자'})
              </option>
            ))}
          </select>
        </Field>
        <Field label="범위" htmlFor="dl-scope">
          <select id="dl-scope" value={scope} onChange={(e) => setScope(e.target.value as 'MENU' | 'FUNCTION')}>
            <option value="MENU">메뉴 접근권 관리 (MENU)</option>
            <option value="FUNCTION">기능 실행권 관리 (FUNCTION)</option>
          </select>
        </Field>
        <Field label="기능 (선택)" htmlFor="dl-action">
          <select id="dl-action" value={action} onChange={(e) => setAction(e.target.value)} disabled={scope !== 'FUNCTION'}>
            <option value="">전체 기능</option>
            {ACTIONS.filter((a) => a !== 'ACCESS').map((a) => (
              <option key={a} value={a}>
                {ACTION_NAMES[a]} ({a})
              </option>
            ))}
          </select>
        </Field>
        <div className="form-actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            위임 등록
          </button>
        </div>
      </form>
    </section>
  )
}
