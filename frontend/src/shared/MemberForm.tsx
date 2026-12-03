import { useState, type FormEvent } from 'react'
import { normalizePhone } from './format'
import { useFieldErrors, type FieldErrors } from './hooks'
import { Field, Notice } from './ui'

export interface MemberFormValues {
  login_id: string
  display_name: string
  email: string
  phone: string | null
  password: string
  password_confirm: string
}

const FIELDS = ['login_id', 'display_name', 'email', 'phone', 'password', 'password_confirm']
const EMPTY = { login_id: '', display_name: '', email: '', phone: '', password: '', password_confirm: '' }

export function validatePassword(password: string, confirm: string, pwField = 'password', confirmField = 'password_confirm'): FieldErrors {
  const errors: FieldErrors = {}
  if (password.length < 12 || password.length > 128) errors[pwField] = '비밀번호는 12~128자로 입력하세요.'
  if (!confirm) errors[confirmField] = '비밀번호 확인을 입력하세요.'
  else if (password !== confirm) errors[confirmField] = '비밀번호와 비밀번호 확인이 일치하지 않습니다.'
  return errors
}

export function validateProfile(v: { display_name: string; email: string; phone: string }): FieldErrors {
  const errors: FieldErrors = {}
  if (!v.display_name.trim()) errors.display_name = '표시 이름을 입력하세요.'
  else if (v.display_name.trim().length > 50) errors.display_name = '표시 이름은 50자 이하로 입력하세요.'
  const email = v.email.trim()
  if (!email) errors.email = '이메일을 입력하세요.'
  else if (email.length > 254 || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errors.email = '이메일 형식을 확인하세요.'
  const phone = normalizePhone(v.phone)
  if (phone && !/^\d{10,11}$/.test(phone)) errors.phone = '휴대전화 번호는 숫자 10~11자리로 입력하세요.'
  return errors
}

interface Props {
  submitLabel: string
  passwordLabel?: string
  onSubmit: (values: MemberFormValues) => Promise<void>
}

export function MemberForm({ submitLabel, passwordLabel = '비밀번호', onSubmit }: Props) {
  const [v, setV] = useState(EMPTY)
  const [busy, setBusy] = useState(false)
  const { errors, setErrors, formError, applyError, reset } = useFieldErrors()

  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setV((s) => ({ ...s, [k]: e.target.value }))
  const clearPasswords = () => setV((s) => ({ ...s, password: '', password_confirm: '' }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    reset()
    const loginId = v.login_id.trim()
    const errs: FieldErrors = { ...validateProfile(v), ...validatePassword(v.password, v.password_confirm) }
    if (!/^[a-z0-9_]{4,30}$/.test(loginId)) errs.login_id = '아이디는 영문 소문자·숫자·_ 4~30자로 입력하세요.'
    if (Object.keys(errs).length) {
      setErrors(errs)
      clearPasswords()
      return
    }
    setBusy(true)
    try {
      await onSubmit({
        login_id: loginId,
        display_name: v.display_name.trim(),
        email: v.email.trim().toLowerCase(),
        phone: normalizePhone(v.phone),
        password: v.password,
        password_confirm: v.password_confirm,
      })
    } catch (err) {
      applyError(err, FIELDS)
      clearPasswords()
    } finally {
      setBusy(false)
    }
  }

  const input = (k: keyof typeof EMPTY, type = 'text', autoComplete?: string) => (
    <input
      id={`mf-${k}`}
      type={type}
      value={v[k]}
      onChange={set(k)}
      autoComplete={autoComplete}
      aria-invalid={!!errors[k]}
      aria-describedby={errors[k] ? `mf-${k}-error` : undefined}
    />
  )

  return (
    <form className="form" onSubmit={submit} noValidate>
      {formError && <Notice kind="error">{formError}</Notice>}
      <Field label="아이디" htmlFor="mf-login_id" error={errors.login_id} hint="영문 소문자·숫자·_ 4~30자, 가입 후 변경할 수 없습니다.">
        {input('login_id', 'text', 'username')}
      </Field>
      <Field label="표시 이름" htmlFor="mf-display_name" error={errors.display_name}>
        {input('display_name', 'text', 'nickname')}
      </Field>
      <Field label="이메일" htmlFor="mf-email" error={errors.email}>
        {input('email', 'email', 'email')}
      </Field>
      <Field label="휴대전화 번호 (선택)" htmlFor="mf-phone" error={errors.phone} hint="숫자 10~11자리, 공백·하이픈은 자동으로 제거합니다.">
        {input('phone', 'tel', 'tel')}
      </Field>
      <Field label={passwordLabel} htmlFor="mf-password" error={errors.password} hint="12~128자">
        {input('password', 'password', 'new-password')}
      </Field>
      <Field label={`${passwordLabel} 확인`} htmlFor="mf-password_confirm" error={errors.password_confirm}>
        {input('password_confirm', 'password', 'new-password')}
      </Field>
      <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
        {busy ? '처리 중…' : submitLabel}
      </button>
    </form>
  )
}
