import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { toApiError } from './api'
import { useAuth } from './auth'
import type { Area } from './types'
import { Field, Notice } from './ui'

export function LoginForm({ area, redirectTo }: { area: Area; redirectTo: string }) {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [loginId, setLoginId] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    if (!loginId.trim() || !password) {
      setError('아이디와 비밀번호를 입력하세요.')
      return
    }
    setBusy(true)
    try {
      await login(loginId.trim(), password, area)
      navigate(redirectTo, { replace: true })
    } catch (err) {
      const apiErr = toApiError(err)
      setError(apiErr.status === 403 ? `접근 권한이 없습니다. ${apiErr.message === '접근 권한이 없습니다' ? '' : apiErr.message}`.trim() : apiErr.message)
      setPassword('')
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="form" onSubmit={submit} noValidate>
      {error && <Notice kind="error">{error}</Notice>}
      <Field label="아이디" htmlFor="login-id">
        <input id="login-id" value={loginId} onChange={(e) => setLoginId(e.target.value)} autoComplete="username" autoFocus />
      </Field>
      <Field label="비밀번호" htmlFor="login-password">
        <input id="login-password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" />
      </Field>
      <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
        {busy ? '로그인 중…' : '로그인'}
      </button>
    </form>
  )
}
