import { Link, Outlet } from 'react-router-dom'
import { useAuth } from '../shared/auth'
import { AppHeader } from '../shared/layout'
import { Footer } from '../shared/ui'
import FaqWidget from './components/FaqWidget'

export const USER_ROUTES: Record<string, string> = {
  dashboard: '/',
  stations: '/stations',
  favorites: '/favorites',
  my_requests: '/my-requests',
}

export default function UserLayout() {
  const { hasMenu } = useAuth()
  return (
    <div className="app">
      <a href="#main" className="skip-link">
        본문 바로가기
      </a>
      <AppHeader
        area="USER"
        routes={USER_ROUTES}
        hiddenCodes={['faq']}
        extra={
          <Link to="/me" className="btn btn-ghost btn-sm">
            내 정보
          </Link>
        }
      />
      <main id="main" className="container">
        <Outlet />
      </main>
      <Footer />
      {hasMenu('faq') && <FaqWidget />}
    </div>
  )
}
