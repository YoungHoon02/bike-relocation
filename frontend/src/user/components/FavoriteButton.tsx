import { useState } from 'react'
import { api, toApiError } from '../../shared/api'
import { useAuth } from '../../shared/auth'

export function useFavoriteAccess() {
  const { hasMenu, can } = useAuth()
  const enabled = hasMenu('favorites')
  return { enabled, canAdd: enabled && can('favorites', 'CREATE'), canRemove: enabled && can('favorites', 'UPDATE') }
}

interface Props {
  stationId: string
  stationName: string
  active: boolean
  onChanged: () => void
  onError?: (message: string) => void
  withText?: boolean
}

export default function FavoriteButton({ stationId, stationName, active, onChanged, onError, withText = false }: Props) {
  const { enabled, canAdd, canRemove } = useFavoriteAccess()
  const [busy, setBusy] = useState(false)
  if (!enabled) return null
  const allowed = active ? canRemove : canAdd
  const text = active ? '관심 대여소 해제' : '관심 대여소 추가'

  const toggle = async () => {
    setBusy(true)
    try {
      await api(active ? '/api/favorites/remove' : '/api/favorites/add', { station_id: stationId })
      onChanged()
    } catch (e) {
      onError?.(toApiError(e).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <button
      type="button"
      className={`fav-btn${active ? ' fav-on' : ''}${withText ? ' fav-text' : ''}`}
      aria-pressed={active}
      aria-label={`${stationName} ${text}`}
      title={allowed ? text : '권한이 없습니다'}
      disabled={!allowed || busy}
      onClick={toggle}
    >
      <span aria-hidden="true">{active ? '★' : '☆'}</span>
      {withText && <span>{active ? '관심 대여소' : '관심 대여소 추가'}</span>}
    </button>
  )
}
