import { Link } from 'react-router-dom'
import { api } from '../../shared/api'
import { useAuth } from '../../shared/auth'
import { useQuery } from '../../shared/hooks'
import { AccountFacts, ProfileForm } from '../../shared/ProfileForm'
import type { User } from '../../shared/types'
import { ErrorState, Loading, PageHeader } from '../../shared/ui'

export default function MePage() {
  const { setUser } = useAuth()
  const me = useQuery(() => api<User>('/api/me/detail'), [])

  return (
    <>
      <PageHeader title="내 정보">
        <Link to="/me/password" className="btn btn-ghost btn-sm">
          비밀번호 변경
        </Link>
      </PageHeader>
      {me.error ? (
        <ErrorState error={me.error} onRetry={me.reload} />
      ) : !me.data ? (
        <Loading />
      ) : (
        <div className="two-col">
          <section className="card" aria-labelledby="facts-title">
            <h2 id="facts-title" className="card-title">
              계정 정보
            </h2>
            <AccountFacts user={me.data} />
          </section>
          <section className="card" aria-labelledby="edit-title">
            <h2 id="edit-title" className="card-title">
              정보 수정
            </h2>
            <ProfileForm
              user={me.data}
              canEdit
              onSave={async (v) => {
                const updated = await api<User>('/api/me/update', v)
                setUser(updated)
                return updated
              }}
            />
          </section>
        </div>
      )}
    </>
  )
}
