import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { HERO_IMAGE_ALT, HERO_IMAGE_CREDIT, HERO_IMAGE_SRC } from '../../shared/config'
import { fromPath } from '../../shared/layout'
import { LoginForm } from '../../shared/LoginForm'
import { Brand, Footer, Notice } from '../../shared/ui'

export default function LoginPage() {
  const location = useLocation()
  const [heroMissing, setHeroMissing] = useState(false)
  const signedUp = (location.state as { signedUp?: string } | null)?.signedUp

  return (
    <div className="auth-page">
      <header className="auth-header">
        <Brand />
      </header>
      <main id="main" className="auth-main auth-main-hero">
        <figure className="hero">
          {heroMissing ? (
            <div className="hero-placeholder" aria-hidden="true">
              <span>출근 시간 대여소 순유출을 확인하고 재배치를 점검하세요</span>
            </div>
          ) : (
            <img src={HERO_IMAGE_SRC} alt={HERO_IMAGE_ALT} onError={() => setHeroMissing(true)} />
          )}
          {HERO_IMAGE_CREDIT && !heroMissing && <figcaption>{HERO_IMAGE_CREDIT}</figcaption>}
        </figure>
        <section className="auth-card" aria-labelledby="login-title">
          <h1 id="login-title">로그인</h1>
          {signedUp && <Notice kind="success">회원 가입이 완료되었습니다. {signedUp} 계정으로 로그인하세요.</Notice>}
          <LoginForm area="USER" redirectTo={fromPath(location.state)} />
          <p className="auth-links">
            계정이 없으신가요? <Link to="/signup">회원 가입</Link>
          </p>
        </section>
      </main>
      <Footer />
    </div>
  )
}
