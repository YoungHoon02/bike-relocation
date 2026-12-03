import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../../shared/api'
import { useFieldErrors } from '../../shared/hooks'
import { validatePassword } from '../../shared/MemberForm'
import { Field, Notice, PageHeader } from '../../shared/ui'

const EMPTY = { current_password: '', new_password: '', new_password_confirm: '' }
const FIELDS = Object.keys(EMPTY)

export default function PasswordPage() {
  const [v, setV] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const { errors, setErrors, formError, applyError, reset } = useFieldErrors()

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    reset()
    setDone(false)
    const errs = validatePassword(v.new_password, v.new_password_confirm, 'new_password', 'new_password_confirm')
    if (!v.current_password) errs.current_password = '현재 비밀번호를 입력하세요.'
    if (Object.keys(errs).length) {
      setErrors(errs)
      return
    }
    setBusy(true)
    try {
      await api('/api/me/password', v)
      setV(EMPTY)
      setDone(true)
    } catch (err) {
      applyError(err, FIELDS)
      setV(EMPTY)
    } finally {
      setBusy(false)
    }
  }

  const input = (k: keyof typeof EMPTY, autoComplete: string) => (
    <input
      id={`pw-${k}`}
      type="password"
      value={v[k]}
      onChange={(e) => setV((s) => ({ ...s, [k]: e.target.value }))}
      autoComplete={autoComplete}
      aria-invalid={!!errors[k]}
      aria-describedby={errors[k] ? `pw-${k}-error` : undefined}
    />
  )

  return (
    <>
      <PageHeader title="비밀번호 변경">
        <Link to="/me" className="btn btn-ghost btn-sm">
          ← 내 정보
        </Link>
      </PageHeader>
      <section className="card narrow">
        <form className="form" onSubmit={submit} noValidate>
          {formError && <Notice kind="error">{formError}</Notice>}
          {done && <Notice kind="success">비밀번호를 변경했습니다.</Notice>}
          <Field label="현재 비밀번호" htmlFor="pw-current_password" error={errors.current_password}>
            {input('current_password', 'current-password')}
          </Field>
          <Field label="새 비밀번호" htmlFor="pw-new_password" error={errors.new_password} hint="12~128자">
            {input('new_password', 'new-password')}
          </Field>
          <Field label="새 비밀번호 확인" htmlFor="pw-new_password_confirm" error={errors.new_password_confirm}>
            {input('new_password_confirm', 'new-password')}
          </Field>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? '변경 중…' : '비밀번호 변경'}
          </button>
        </form>
      </section>
    </>
  )
}
