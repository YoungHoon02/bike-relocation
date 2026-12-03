import { useState, type ReactNode } from 'react'
import { Link, Navigate, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from './auth'
import type { Area, Menu } from './types'
import { Brand, ErrorState, Forbidden, Loading } from './ui'

export function menuPath(menu: Menu, routes: Record<string, string>, basePrefix = ''): string {
  if (routes[menu.code]) return routes[menu.code]
  const p = menu.path || '/'
  return basePrefix && p.startsWith(basePrefix) ? p.slice(basePrefix.length) || '/' : p
}

interface HeaderProps {
  area: Area
  routes: Record<string, string>
  hiddenCodes?: string[]
  basePrefix?: string
  extra?: ReactNode
}

export function AppHeader({ area, routes, hiddenCodes = [], basePrefix, extra }: HeaderProps) {
  const { user, areaMenus, logout } = useAuth()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const menus = areaMenus(area).filter((m) => !hiddenCodes.includes(m.code))

  const onLogout = async () => {
    setBusy(true)
    try {
      await logout()
    } catch {
      // 서버 오류여도 화면 세션은 정리하고 로그인으로 보낸다.
    } finally {
      navigate('/login', { replace: true })
    }
  }

  return (
    <header className="app-header">
      <div className="app-header-inner">
        <Brand admin={area === 'ADMIN'} />
        <div className="app-header-user">
          {user && (
            <span className="user-name">
              {user.display_name}
              <span className="user-role">{user.role.name}</span>
            </span>
          )}
          {extra}
          <button type="button" className="btn btn-ghost btn-sm" onClick={onLogout} disabled={busy}>
            로그아웃
          </button>
        </div>
      </div>
      <nav className="app-nav" aria-label="주 메뉴">
        <ul>
          {menus.map((m) => {
            const to = menuPath(m, routes, basePrefix)
            return (
              <li key={m.code}>
                <NavLink to={to} end={to === '/'}>
                  {m.name}
                </NavLink>
              </li>
            )
          })}
        </ul>
      </nav>
    </header>
  )
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { loading, user, bootError, refresh } = useAuth()
  const location = useLocation()
  if (loading) return <Loading />
  if (!user) {
    if (bootError)
      return (
        <main className="container">
          <ErrorState error={bootError} onRetry={() => void refresh()} />
        </main>
      )
    return <Navigate to="/login" replace state={{ from: location }} />
  }
  return <>{children}</>
}

export function RequireMenu({ code, children }: { code: string; children: ReactNode }) {
  const { hasMenu } = useAuth()
  if (!hasMenu(code)) return <Forbidden message="이 메뉴에 접근할 권한이 없거나 메뉴가 비활성화되었습니다." />
  return <>{children}</>
}

export function FirstMenuRedirect({ area, routes, basePrefix }: { area: Area; routes: Record<string, string>; basePrefix?: string }) {
  const { areaMenus } = useAuth()
  const first = areaMenus(area).find((m) => m.code !== 'faq')
  if (!first) return <Forbidden message="사용할 수 있는 메뉴가 없습니다." />
  return <Navigate to={menuPath(first, routes, basePrefix)} replace />
}

export function NotFound() {
  return (
    <div className="state state-empty">
      <p className="state-title">페이지를 찾을 수 없습니다</p>
      <Link to="/" className="btn btn-ghost">
        처음으로
      </Link>
    </div>
  )
}

export function fromPath(state: unknown, fallback = '/'): string {
  const from = (state as { from?: { pathname: string; search?: string } } | null)?.from
  return from ? `${from.pathname}${from.search ?? ''}` : fallback
}
