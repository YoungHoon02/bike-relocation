import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { MemberForm } from '../../shared/MemberForm'
import type { User } from '../../shared/types'
import { Forbidden, PageHeader } from '../../shared/ui'

export default function MemberNewPage() {
  const { can } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const back = (location.state as { back?: string } | null)?.back ?? ''

  return (
    <>
      <PageHeader title="신규 회원 등록">
        <Link to={`/members${back}`} className="btn btn-ghost btn-sm">
          ← 회원 목록
        </Link>
      </PageHeader>
      {!can('members', 'CREATE') ? (
        <Forbidden message="회원 등록 권한이 없습니다." />
      ) : (
        <section className="card narrow">
          <p className="muted">일반 사용자 역할로 등록되며, 역할 변경은 권한 관리 절차를 따릅니다.</p>
          <MemberForm
            submitLabel="등록"
            passwordLabel="초기 비밀번호"
            onSubmit={async (values) => {
              const user = await api<User>('/api/admin/members/create', values)
              navigate(`/members?detail=${user.id}`, { state: { created: user.login_id } })
            }}
          />
        </section>
      )}
    </>
  )
}
