import { useState } from 'react'
import { api } from '../../shared/api'
import { ACTION_NAMES, ROLE_OPTIONS, label } from '../../shared/format'
import { useQuery } from '../../shared/hooks'
import type { Paged } from '../../shared/types'
import { EmptyState, ErrorState, Loading, Pagination } from '../../shared/ui'

interface PermissionLog {
  id: number
  actor: unknown
  log_type: string
  target_role: unknown
  menu: unknown
  action: string | null
  change_type: string
  detail: string | null
  created_at: string
}

const SIZE = 20
const LOG_TYPES: Record<string, string> = { PERMISSION: '권한', MENU: '메뉴', DELEGATION: '위임' }
const CHANGE_TYPES: Record<string, string> = { GRANT: '부여', REVOKE: '회수', UPDATE: '수정', CREATE: '생성', DEACTIVATE: '해제' }

export default function PermissionLogs() {
  const [logType, setLogType] = useState('')
  const [roleCode, setRoleCode] = useState('')
  const [page, setPage] = useState(1)
  const list = useQuery(
    () => api<Paged<PermissionLog>>('/api/admin/permission-logs/list', { log_type: logType || null, role_code: roleCode || null, page, size: SIZE }),
    [logType, roleCode, page],
  )

  return (
    <section className="card">
      <div className="filter-row">
        <div className="filter">
          <label htmlFor="pl-type">기록 종류</label>
          <select
            id="pl-type"
            value={logType}
            onChange={(e) => {
              setLogType(e.target.value)
              setPage(1)
            }}
          >
            <option value="">전체</option>
            {Object.entries(LOG_TYPES).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <div className="filter">
          <label htmlFor="pl-role">대상 역할</label>
          <select
            id="pl-role"
            value={roleCode}
            onChange={(e) => {
              setRoleCode(e.target.value)
              setPage(1)
            }}
          >
            <option value="">전체</option>
            {ROLE_OPTIONS.map((r) => (
              <option key={r.code} value={r.code}>
                {r.name}
              </option>
            ))}
          </select>
        </div>
      </div>
      {list.error ? (
        <ErrorState error={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading />
      ) : list.data.items.length === 0 ? (
        <EmptyState />
      ) : (
        <div aria-busy={list.loading}>
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th scope="col">변경 시각</th>
                  <th scope="col">변경자</th>
                  <th scope="col">종류</th>
                  <th scope="col">대상 역할</th>
                  <th scope="col">메뉴</th>
                  <th scope="col">기능</th>
                  <th scope="col">변경</th>
                  <th scope="col">내용</th>
                </tr>
              </thead>
              <tbody>
                {list.data.items.map((l) => (
                  <tr key={l.id}>
                    <td>{l.created_at}</td>
                    <td>{label(l.actor)}</td>
                    <td>{LOG_TYPES[l.log_type] ?? l.log_type}</td>
                    <td>{label(l.target_role)}</td>
                    <td>{label(l.menu)}</td>
                    <td>{l.action ? ACTION_NAMES[l.action] ?? l.action : '-'}</td>
                    <td>{CHANGE_TYPES[l.change_type] ?? l.change_type}</td>
                    <td>{l.detail ?? '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Pagination page={page} size={SIZE} total={list.data.total} onChange={setPage} />
        </div>
      )}
    </section>
  )
}
