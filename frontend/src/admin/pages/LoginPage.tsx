import { useLocation } from 'react-router-dom'
import { fromPath } from '../../shared/layout'
import { LoginForm } from '../../shared/LoginForm'
import { Brand, Footer } from '../../shared/ui'

export default function LoginPage() {
  const location = useLocation()
  return (
    <div className="auth-page auth-page-admin">
      <header className="auth-header">
        <Brand admin to="/login" />
      </header>
      <main id="main" className="auth-main">
        <section className="auth-card" aria-labelledby="admin-login-title">
          <h1 id="admin-login-title">관리자 로그인</h1>
          <p className="muted">관리자 메뉴 접근 권한이 있는 계정만 로그인할 수 있습니다.</p>
          <LoginForm area="ADMIN" redirectTo={fromPath(location.state)} />
          <p className="auth-links">
            <a href="/login">사용자 로그인으로 이동</a>
          </p>
        </section>
      </main>
      <Footer />
    </div>
  )
}
