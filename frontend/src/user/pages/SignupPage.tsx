import { Link, useNavigate } from 'react-router-dom'
import { api } from '../../shared/api'
import { MemberForm } from '../../shared/MemberForm'
import { Brand, Footer } from '../../shared/ui'

export default function SignupPage() {
  const navigate = useNavigate()
  return (
    <div className="auth-page">
      <header className="auth-header">
        <Brand />
      </header>
      <main id="main" className="auth-main">
        <section className="auth-card" aria-labelledby="signup-title">
          <h1 id="signup-title">회원 가입</h1>
          <MemberForm
            submitLabel="가입하기"
            onSubmit={async (values) => {
              const res = await api<{ id: number; login_id: string }>('/api/auth/signup', values)
              navigate('/login', { replace: true, state: { signedUp: res.login_id } })
            }}
          />
          <p className="auth-links">
            이미 계정이 있으신가요? <Link to="/login">로그인</Link>
          </p>
        </section>
      </main>
      <Footer />
    </div>
  )
}
