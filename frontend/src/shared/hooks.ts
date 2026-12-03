import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'
import { ApiError, toApiError } from './api'

export interface QueryState<T> {
  data?: T
  error?: ApiError
  loading: boolean
  reload: () => void
}

export function useQuery<T>(fn: () => Promise<T>, deps: unknown[], enabled = true): QueryState<T> {
  const [state, setState] = useState<{ data?: T; error?: ApiError; loading: boolean }>({ loading: enabled })
  const [tick, setTick] = useState(0)
  const fnRef = useRef(fn)
  fnRef.current = fn

  useEffect(() => {
    if (!enabled) {
      setState({ loading: false })
      return
    }
    let alive = true
    setState((s) => ({ data: s.data, loading: true }))
    fnRef.current().then(
      (data) => alive && setState({ data, loading: false }),
      (e) => alive && setState({ error: toApiError(e), loading: false }),
    )
    return () => {
      alive = false
    }
  }, [...deps, tick, enabled])

  const reload = useCallback(() => setTick((t) => t + 1), [])
  return { ...state, reload }
}

// 목록 → 상세 → 뒤로 가기 때 데이터가 비동기로 다시 그려진 뒤에 스크롤을 복원해야 하므로 직접 관리한다.
export function useScrollRestore(ready: boolean) {
  const location = useLocation()
  const navType = useNavigationType()
  const key = `scroll:${location.pathname}${location.search}`
  const restored = useRef(false)

  useEffect(() => {
    restored.current = false
  }, [key])

  useEffect(() => {
    let frame = 0
    const onScroll = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => sessionStorage.setItem(key, String(window.scrollY)))
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
    }
  }, [key])

  useEffect(() => {
    if (!ready || restored.current) return
    restored.current = true
    const saved = sessionStorage.getItem(key)
    if (navType === 'POP' && saved) window.scrollTo(0, Number(saved))
    else if (navType !== 'POP') window.scrollTo(0, 0)
  }, [ready, key, navType])
}

export interface FieldErrors {
  [field: string]: string
}

export function useFieldErrors() {
  const [errors, setErrors] = useState<FieldErrors>({})
  const [formError, setFormError] = useState<string>('')

  const applyError = useCallback((e: unknown, known: string[]) => {
    const err = toApiError(e)
    if (err.field && known.includes(err.field)) {
      setErrors({ [err.field]: err.message })
      setFormError('')
    } else {
      setErrors({})
      setFormError(err.status === 403 ? `접근 권한이 없습니다. ${err.message === '접근 권한이 없습니다' ? '' : err.message}`.trim() : err.message)
    }
    return err
  }, [])

  const reset = useCallback(() => {
    setErrors({})
    setFormError('')
  }, [])

  return { errors, setErrors, formError, setFormError, applyError, reset }
}
