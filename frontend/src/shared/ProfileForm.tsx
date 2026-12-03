import { useEffect, useState, type FormEvent } from 'react'
import { normalizePhone } from './format'
import { useFieldErrors } from './hooks'
import { validateProfile } from './MemberForm'
import type { User } from './types'
import { Field, Notice } from './ui'

export interface ProfileValues {
  display_name: string
  email: string
  phone: string | null
}

const FIELDS = ['display_name', 'email', 'phone']
const toForm = (u: User) => ({ display_name: u.display_name, email: u.email, phone: u.phone ?? '' })

export function ProfileForm({ user, canEdit, onSave, idPrefix = 'pf' }: { user: User; canEdit: boolean; onSave: (v: ProfileValues) => Promise<User>; idPrefix?: string }) {
  const [v, setV] = useState(toForm(user))
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState('')
  const { errors, setErrors, formError, applyError, reset } = useFieldErrors()

  useEffect(() => setV(toForm(user)), [user])

  const dirty = v.display_name !== user.display_name || v.email !== user.email || v.phone !== (user.phone ?? '')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    reset()
    setSaved('')
    const errs = validateProfile(v)
    if (Object.keys(errs).length) {
      setErrors(errs)
      return
    }
    setBusy(true)
    try {
      const updated = await onSave({ display_name: v.display_name.trim(), email: v.email.trim().toLowerCase(), phone: normalizePhone(v.phone) })
      setV(toForm(updated))
      setSaved('저장했습니다.')
    } catch (err) {
      applyError(err, FIELDS)
    } finally {
      setBusy(false)
    }
  }

  const cancel = () => {
    setV(toForm(user))
    reset()
    setSaved('')
  }

  const input = (k: keyof typeof v, type: string, autoComplete: string) => (
    <input
      id={`${idPrefix}-${k}`}
      type={type}
      value={v[k]}
      onChange={(e) => setV((s) => ({ ...s, [k]: e.target.value }))}
      readOnly={!canEdit}
      autoComplete={autoComplete}
      aria-invalid={!!errors[k]}
      aria-describedby={errors[k] ? `${idPrefix}-${k}-error` : undefined}
    />
  )

  return (
    <form className="form" onSubmit={submit} noValidate>
      {formError && <Notice kind="error">{formError}</Notice>}
      {saved && <Notice kind="success">{saved}</Notice>}
      <Field label="표시 이름" htmlFor={`${idPrefix}-display_name`} error={errors.display_name}>
        {input('display_name', 'text', 'nickname')}
      </Field>
      <Field label="이메일" htmlFor={`${idPrefix}-email`} error={errors.email}>
        {input('email', 'email', 'email')}
      </Field>
      <Field label="휴대전화 번호 (선택)" htmlFor={`${idPrefix}-phone`} error={errors.phone} hint="비우면 번호가 삭제됩니다.">
        {input('phone', 'tel', 'tel')}
      </Field>
      {canEdit ? (
        <div className="button-row">
          <button type="submit" className="btn btn-primary" disabled={busy || !dirty}>
            {busy ? '저장 중…' : '저장'}
          </button>
          <button type="button" className="btn btn-ghost" onClick={cancel} disabled={busy || !dirty}>
            취소
          </button>
        </div>
      ) : (
        <p className="muted">수정 권한이 없습니다.</p>
      )}
    </form>
  )
}

export function AccountFacts({ user }: { user: User }) {
  return (
    <dl className="kv">
      <div>
        <dt>아이디</dt>
        <dd>{user.login_id}</dd>
      </div>
      <div>
        <dt>역할</dt>
        <dd>{user.role.name}</dd>
      </div>
      <div>
        <dt>계정 상태</dt>
        <dd>{user.is_active ? '활성' : '비활성'}</dd>
      </div>
      <div>
        <dt>가입일</dt>
        <dd>{user.created_at}</dd>
      </div>
      <div>
        <dt>등록 경로</dt>
        <dd>{user.signup_source === 'ADMIN' ? '관리자 등록' : user.signup_source === 'SELF' ? '직접 가입' : user.signup_source}</dd>
      </div>
    </dl>
  )
}
