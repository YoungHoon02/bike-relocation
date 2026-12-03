import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { ApiError, api, setUnauthorizedHandler, toApiError } from './api'
import type { Action, Area, AuthPayload, Menu, Permissions, User } from './types'

interface AuthContextValue {
  loading: boolean
  user: User | null
  menus: Menu[]
  permissions: Permissions
  bootError: ApiError | null
  refresh: () => Promise<void>
  login: (loginId: string, password: string, area: Area) => Promise<void>
  logout: () => Promise<void>
  setUser: (user: User) => void
  can: (menuCode: string, action: Action) => boolean
  hasMenu: (menuCode: string) => boolean
  areaMenus: (area: Area) => Menu[]
}

const AuthContext = createContext<AuthContextValue | null>(null)

interface State {
  loading: boolean
  user: User | null
  menus: Menu[]
  permissions: Permissions
}

const EMPTY: State = { loading: false, user: null, menus: [], permissions: {} }

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<State>({ ...EMPTY, loading: true })
  const [bootError, setBootError] = useState<ApiError | null>(null)

  const apply = useCallback((p: AuthPayload | null) => {
    setState(p ? { loading: false, user: p.user, menus: p.menus ?? [], permissions: p.permissions ?? {} } : EMPTY)
  }, [])

  const refresh = useCallback(async () => {
    setState((s) => (s.user ? s : { ...s, loading: true }))
    try {
      apply(await api<AuthPayload>('/api/auth/me'))
      setBootError(null)
    } catch (e) {
      const err = toApiError(e)
      if (err.status === 401) {
        apply(null)
        setBootError(null)
      } else {
        setState((s) => ({ ...s, loading: false }))
        setBootError(err)
      }
    }
  }, [apply])

  useEffect(() => {
    setUnauthorizedHandler(() => apply(null))
    void refresh()
    return () => setUnauthorizedHandler(null)
  }, [apply, refresh])

  const value = useMemo<AuthContextValue>(() => {
    const isSuper = state.user?.role.code === 'SUPER_ADMIN'
    return {
      ...state,
      bootError,
      refresh,
      login: async (login_id, password, area) => {
        apply(await api<AuthPayload>('/api/auth/login', { login_id, password, area }))
        setBootError(null)
      },
      logout: async () => {
        try {
          await api('/api/auth/logout')
        } finally {
          apply(null)
        }
      },
      setUser: (user) => setState((s) => ({ ...s, user })),
      can: (menuCode, action) => isSuper || (state.permissions[menuCode]?.includes(action) ?? false),
      hasMenu: (menuCode) => state.menus.some((m) => m.code === menuCode),
      areaMenus: (area) => state.menus.filter((m) => m.area === area).sort((a, b) => a.sort_order - b.sort_order),
    }
  }, [state, bootError, refresh, apply])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('AuthProvider가 필요합니다.')
  return ctx
}
