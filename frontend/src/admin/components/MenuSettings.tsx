import { useEffect, useState } from 'react'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { useQuery } from '../../shared/hooks'
import type { Menu } from '../../shared/types'
import { ErrorState, Loading, Notice } from '../../shared/ui'

type Draft = { name: string; sort_order: string; is_active: boolean }

export function useAdminMenus() {
  return useQuery(() => api<{ items: Menu[] }>('/api/admin/menus/list'), [])
}

export default function MenuSettings() {
  const { user, can, refresh } = useAuth()
  const menus = useAdminMenus()
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const [busy, setBusy] = useState('')
  const [msg, setMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)
  const editable = user?.role.code === 'SUPER_ADMIN' && can('permissions', 'UPDATE')

  useEffect(() => {
    if (!menus.data) return
    setDrafts(Object.fromEntries(menus.data.items.map((m) => [m.code, { name: m.name, sort_order: String(m.sort_order), is_active: m.is_active ?? true }])))
  }, [menus.data])

  const save = async (m: Menu) => {
    const d = drafts[m.code]
    const sort = Number(d.sort_order)
    if (!d.name.trim() || !Number.isInteger(sort)) {
      setMsg({ kind: 'error', text: '메뉴 이름과 정수 정렬 순서를 입력하세요.' })
      return
    }
    setBusy(m.code)
    setMsg(null)
    try {
      await api('/api/admin/menus/update', { menu_code: m.code, name: d.name.trim(), sort_order: sort, is_active: d.is_active })
      setMsg({ kind: 'success', text: `${d.name.trim()} 메뉴 설정을 저장했습니다.` })
      menus.reload()
      void refresh()
    } catch (e) {
      setMsg({ kind: 'error', text: toApiError(e).message })
    } finally {
      setBusy('')
    }
  }

  if (menus.error) return <ErrorState error={menus.error} onRetry={menus.reload} />
  if (!menus.data) return <Loading />

  const sorted = [...menus.data.items].sort((a, b) => a.area.localeCompare(b.area) || a.sort_order - b.sort_order)

  return (
    <section className="card">
      {!editable && <Notice>메뉴 설정 변경은 최고관리자만 할 수 있습니다. 현재는 조회만 가능합니다.</Notice>}
      {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">코드</th>
              <th scope="col">화면</th>
              <th scope="col">경로</th>
              <th scope="col">이름</th>
              <th scope="col">정렬 순서</th>
              <th scope="col">활성</th>
              <th scope="col">
                <span className="sr-only">저장</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {sorted.map((m) => {
              const d = drafts[m.code]
              if (!d) return null
              const dirty = d.name !== m.name || d.sort_order !== String(m.sort_order) || d.is_active !== (m.is_active ?? true)
              const set = (patch: Partial<Draft>) => setDrafts((s) => ({ ...s, [m.code]: { ...s[m.code], ...patch } }))
              return (
                <tr key={m.code}>
                  <td>
                    <code>{m.code}</code>
                  </td>
                  <td>{m.area === 'ADMIN' ? '관리자' : '사용자'}</td>
                  <td>{m.path}</td>
                  <td>
                    <input aria-label={`${m.code} 이름`} value={d.name} maxLength={50} disabled={!editable} onChange={(e) => set({ name: e.target.value })} />
                  </td>
                  <td>
                    <input
                      aria-label={`${m.code} 정렬 순서`}
                      type="number"
                      className="input-narrow"
                      value={d.sort_order}
                      disabled={!editable}
                      onChange={(e) => set({ sort_order: e.target.value })}
                    />
                  </td>
                  <td>
                    <input
                      type="checkbox"
                      className="toggle"
                      role="switch"
                      aria-label={`${m.code} 활성`}
                      checked={d.is_active}
                      disabled={!editable || m.code === 'permissions'}
                      onChange={(e) => set({ is_active: e.target.checked })}
                    />
                  </td>
                  <td>
                    {editable && (
                      <button type="button" className="btn btn-primary btn-sm" disabled={!dirty || busy === m.code} onClick={() => void save(m)}>
                        저장
                      </button>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}
