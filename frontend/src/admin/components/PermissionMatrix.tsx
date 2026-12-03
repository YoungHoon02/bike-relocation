import { useEffect, useState } from 'react'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { ACTION_NAMES } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { Role } from '../../shared/types'
import { EmptyState, ErrorState, Loading, Notice } from '../../shared/ui'

interface MatrixRow {
  menu: { id: number; code: string; name: string; area: string; is_active: boolean }
  grants: Record<string, boolean>
  editable: Record<string, boolean>
}

interface Matrix {
  role: Role
  actions: string[]
  rows: MatrixRow[]
}

export default function PermissionMatrix() {
  const { can } = useAuth()
  const roles = useQuery(() => api<{ items: Role[] }>('/api/admin/roles/list'), [])
  const manageable = roles.data?.items.filter((r) => r.manageable) ?? []
  const [roleCode, setRoleCode] = useState('')
  const [pending, setPending] = useState('')
  const [msg, setMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)
  const canUpdate = can('permissions', 'UPDATE')

  useEffect(() => {
    if (!roleCode && manageable.length) setRoleCode(manageable[0].code)
  }, [roleCode, manageable])

  const matrix = useQuery(() => api<Matrix>('/api/admin/permissions/matrix', { role_code: roleCode }), [roleCode], !!roleCode)

  const toggle = async (row: MatrixRow, action: string) => {
    const key = `${row.menu.code}:${action}`
    const granted = !row.grants[action]
    setPending(key)
    setMsg(null)
    try {
      await api('/api/admin/permissions/set', { role_code: roleCode, menu_code: row.menu.code, action, granted })
      setMsg({ kind: 'success', text: `${row.menu.name} · ${ACTION_NAMES[action] ?? action} 권한을 ${granted ? '부여' : '회수'}했습니다. 다음 요청부터 적용됩니다.` })
    } catch (e) {
      const err = toApiError(e)
      setMsg({ kind: 'error', text: err.status === 403 ? `접근 권한이 없습니다. ${err.message}` : err.message })
    } finally {
      setPending('')
      matrix.reload()
    }
  }

  if (roles.error) return <ErrorState error={roles.error} onRetry={roles.reload} />
  if (!roles.data) return <Loading />
  if (manageable.length === 0) return <EmptyState text="관리할 수 있는 하위 역할이 없습니다" />

  const m = matrix.data

  return (
    <section className="card">
      <div className="filter-row">
        <div className="filter">
          <label htmlFor="pm-role">대상 역할</label>
          <select id="pm-role" value={roleCode} onChange={(e) => setRoleCode(e.target.value)}>
            {manageable.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {!canUpdate && <Notice>수정 권한이 없어 조회만 할 수 있습니다.</Notice>}
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      {matrix.error ? (
        <ErrorState error={matrix.error} onRetry={matrix.reload} />
      ) : !m ? (
        <Loading />
      ) : (
        <div className="table-wrap" aria-busy={matrix.loading}>
          <table className="table matrix">
            <caption className="sr-only">{m.role.name} 역할의 메뉴별 권한</caption>
            <thead>
              <tr>
                <th scope="col">메뉴</th>
                <th scope="col">화면</th>
                {m.actions.map((a) => (
                  <th key={a} scope="col" className="center">
                    {ACTION_NAMES[a] ?? a}
                    <span className="muted block">{a}</span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {m.rows.map((row) => (
                <tr key={row.menu.code}>
                  <th scope="row">
                    {row.menu.name}
                    {!row.menu.is_active && <span className="badge badge-off">비활성</span>}
                  </th>
                  <td>{row.menu.area === 'ADMIN' ? '관리자' : '사용자'}</td>
                  {m.actions.map((a) => {
                    const key = `${row.menu.code}:${a}`
                    return (
                      <td key={a} className="center">
                        <input
                          type="checkbox"
                          className="toggle"
                          role="switch"
                          aria-label={`${row.menu.name} ${ACTION_NAMES[a] ?? a}`}
                          checked={!!row.grants[a]}
                          disabled={!canUpdate || !row.editable[a] || !!pending}
                          aria-busy={pending === key}
                          onChange={() => void toggle(row, a)}
                        />
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
