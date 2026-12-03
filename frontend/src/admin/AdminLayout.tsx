import { useNavigate } from 'react-router-dom'
import { Outlet } from 'react-router-dom'
import { useAuth } from '../shared/auth'
import { AppHeader } from '../shared/layout'
import { Brand, Footer, Forbidden } from '../shared/ui'

export const ADMIN_ROUTES: Record<string, string> = {
  members: '/members',
  permissions: '/permissions',
  results: '/results',
  raw_data: '/raw-data',
  inspections: '/inspections',
}

export const ADMIN_PREFIX = '/admin'

export default function AdminLayout() {
  const { areaMenus, logout } = useAuth()
  const navigate = useNavigate()

  if (areaMenus('ADMIN').length === 0)
    return (
      <div className="app">
        <header className="app-header">
          <div className="app-header-inner">
            <Brand admin />
          </div>
        </header>
        <main id="main" className="container">
          <Forbidden message="관리자 메뉴에 접근할 권한이 없습니다.">
            <div className="button-row">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => void logout().finally(() => navigate('/login', { replace: true }))}
              >
                다른 계정으로 로그인
              </button>
              <a className="btn btn-ghost" href="/">
                사용자 화면으로
              </a>
            </div>
          </Forbidden>
        </main>
        <Footer />
      </div>
    )

  return (
    <div className="app app-admin">
      <a href="#main" className="skip-link">
        본문 바로가기
      </a>
      <AppHeader area="ADMIN" routes={ADMIN_ROUTES} basePrefix={ADMIN_PREFIX} />
      <main id="main" className="container container-wide">
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
