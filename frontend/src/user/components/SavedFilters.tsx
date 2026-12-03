import { useState, type FormEvent } from 'react'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { useQuery } from '../../shared/hooks'
import type { SavedFilter, SavedFilterValue } from '../../shared/types'
import { Notice } from '../../shared/ui'

export default function SavedFilters({ current, onLoad }: { current: SavedFilterValue; onLoad: (f: SavedFilterValue) => void }) {
  const { can } = useAuth()
  const allowed = can('stations', 'VIEW')
  const list = useQuery(() => api<{ items: SavedFilter[] }>('/api/saved-filters/list'), [], allowed)
  const [name, setName] = useState('')
  const [selected, setSelected] = useState('')
  const [msg, setMsg] = useState<{ kind: 'success' | 'error'; text: string } | null>(null)

  if (!allowed) return null
  const items = list.data?.items ?? []

  const run = async (fn: () => Promise<string>) => {
    setMsg(null)
    try {
      setMsg({ kind: 'success', text: await fn() })
      list.reload()
    } catch (e) {
      setMsg({ kind: 'error', text: toApiError(e).message })
    }
  }

  const save = (e: FormEvent) => {
    e.preventDefault()
    const n = name.trim()
    if (!n) {
      setMsg({ kind: 'error', text: '저장할 조건 이름을 입력하세요.' })
      return
    }
    void run(async () => {
      await api('/api/saved-filters/save', { name: n, filter: current })
      setName('')
      return `'${n}' 조건을 저장했습니다.`
    })
  }

  const load = () => {
    const f = items.find((i) => String(i.id) === selected)
    if (f) {
      onLoad(f.filter)
      setMsg({ kind: 'success', text: `'${f.name}' 조건을 불러왔습니다.` })
    }
  }

  const remove = () => {
    const f = items.find((i) => String(i.id) === selected)
    if (!f) return
    void run(async () => {
      await api('/api/saved-filters/delete', { id: f.id })
      setSelected('')
      return `'${f.name}' 조건을 삭제했습니다.`
    })
  }

  return (
    <details className="saved-filters">
      <summary>저장한 조회 조건</summary>
      <div className="saved-filters-body">
        <form className="inline-form" onSubmit={save}>
          <label htmlFor="sf-name" className="sr-only">
            조건 이름
          </label>
          <input id="sf-name" placeholder="현재 조건 이름" maxLength={50} value={name} onChange={(e) => setName(e.target.value)} />
          <button type="submit" className="btn btn-primary btn-sm">
            현재 조건 저장
          </button>
        </form>
        <div className="inline-form">
          <label htmlFor="sf-select" className="sr-only">
            저장한 조건
          </label>
          <select id="sf-select" value={selected} onChange={(e) => setSelected(e.target.value)} disabled={!!list.error}>
            <option value="">{list.loading ? '불러오는 중…' : items.length ? '조건 선택' : '저장한 조건 없음'}</option>
            {items.map((i) => (
              <option key={i.id} value={i.id}>
                {i.name}
              </option>
            ))}
          </select>
          <button type="button" className="btn btn-ghost btn-sm" onClick={load} disabled={!selected}>
            불러오기
          </button>
          <button type="button" className="btn btn-danger btn-sm" onClick={remove} disabled={!selected}>
            삭제
          </button>
        </div>
        {list.error && (
          <Notice kind="error">
            저장한 조건을 불러오지 못했습니다.{' '}
            <button type="button" className="link-button" onClick={list.reload}>
              다시 시도
            </button>
          </Notice>
        )}
        {msg && <Notice kind={msg.kind}>{msg.text}</Notice>}
      </div>
    </details>
  )
}
