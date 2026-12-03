import { useEffect, useRef, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { ApiError, RowError } from './api'
import { DATA_NOTE, SERVICE_NAME, STATUS_NAMES } from './format'
import type { Meta } from './types'

export function Brand({ admin = false, to = '/' }: { admin?: boolean; to?: string }) {
  return (
    <Link to={to} className="brand">
      <img src="/assets/edu-logo.png" alt="EDU" className="brand-logo" />
      <span className="brand-name">{admin ? `${SERVICE_NAME} 관리자` : SERVICE_NAME}</span>
    </Link>
  )
}

export function Footer() {
  return (
    <footer className="footer">
      <p>{DATA_NOTE}</p>
    </footer>
  )
}

export function Loading({ text = '불러오는 중…' }: { text?: string }) {
  return (
    <div className="state state-loading" role="status" aria-live="polite">
      <span className="spinner" aria-hidden="true" />
      {text}
    </div>
  )
}

export function Forbidden({ message, children }: { message?: string; children?: ReactNode }) {
  return (
    <div className="state state-forbidden" role="alert">
      <p className="state-title">접근 권한이 없습니다</p>
      {message && message !== '접근 권한이 없습니다' && <p className="state-sub">{message}</p>}
      {children}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  if (error.status === 403) return <Forbidden message={error.message} />
  return (
    <div className="state state-error" role="alert">
      <p className="state-title">데이터를 불러오지 못했습니다</p>
      <p className="state-sub">
        {error.message}
        {error.traceId && ` (추적 ID: ${error.traceId})`}
      </p>
      {onRetry && (
        <button type="button" className="btn btn-primary" onClick={onRetry}>
          다시 시도
        </button>
      )}
    </div>
  )
}

export function EmptyState({ text = '조건에 맞는 데이터가 없습니다', children }: { text?: string; children?: ReactNode }) {
  return (
    <div className="state state-empty" role="status">
      <p className="state-title">{text}</p>
      {children}
    </div>
  )
}

export const NoResultState = () => <EmptyState text="반영된 결과가 없습니다" />

export function MetaBar({ meta }: { meta: Meta }) {
  return (
    <dl className="meta-bar">
      <div>
        <dt>기준 기간</dt>
        <dd>{meta.period_start && meta.period_end ? `${meta.period_start} ~ ${meta.period_end}` : '-'}</dd>
      </div>
      <div>
        <dt>단위</dt>
        <dd>{meta.unit || '건'}</dd>
      </div>
      <div>
        <dt>현재 결과 업로드 시각</dt>
        <dd>{meta.uploaded_at ?? '-'}</dd>
      </div>
      {meta.file_name && (
        <div>
          <dt>결과 파일</dt>
          <dd>{meta.file_name}</dd>
        </div>
      )}
    </dl>
  )
}

export function Pagination({ page, size, total, onChange }: { page: number; size: number; total: number; onChange: (p: number) => void }) {
  const pages = Math.max(1, Math.ceil(total / size))
  const start = Math.max(1, Math.min(page - 2, pages - 4))
  const nums = Array.from({ length: Math.min(5, pages) }, (_, i) => start + i)
  return (
    <nav className="pagination" aria-label="페이지 이동">
      <span className="pagination-total">
        총 <strong>{total.toLocaleString('ko-KR')}</strong>건 · {page}/{pages}쪽
      </span>
      <div className="pagination-buttons">
        <button type="button" className="btn btn-ghost btn-sm" disabled={page <= 1} onClick={() => onChange(page - 1)}>
          이전
        </button>
        {nums.map((n) => (
          <button
            key={n}
            type="button"
            className={`btn btn-sm ${n === page ? 'btn-primary' : 'btn-ghost'}`}
            aria-current={n === page ? 'page' : undefined}
            onClick={() => onChange(n)}
          >
            {n}
          </button>
        ))}
        <button type="button" className="btn btn-ghost btn-sm" disabled={page >= pages} onClick={() => onChange(page + 1)}>
          다음
        </button>
      </div>
    </nav>
  )
}

export function Field({ label, htmlFor, error, hint, children }: { label: string; htmlFor: string; error?: string; hint?: string; children: ReactNode }) {
  return (
    <div className={`field${error ? ' field-invalid' : ''}`}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && !error && <p className="field-hint">{hint}</p>}
      {error && (
        <p className="field-error" id={`${htmlFor}-error`} role="alert">
          {error}
        </p>
      )}
    </div>
  )
}

export function Notice({ kind = 'info', children }: { kind?: 'info' | 'success' | 'error' | 'warn'; children: ReactNode }) {
  return (
    <div className={`notice notice-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
    </div>
  )
}

export function StatusBadge({ status, name }: { status: string; name?: string }) {
  return <span className={`badge badge-status-${status.toLowerCase()}`}>{name ?? STATUS_NAMES[status] ?? status}</span>
}

export function CandidateBadge() {
  return <span className="badge badge-candidate">재배치 점검 후보</span>
}

export function Drawer({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  const closeRef = useRef(onClose)
  closeRef.current = onClose
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    ref.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && closeRef.current()
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      opener?.focus?.()
    }
  }, [])
  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <div className="drawer" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref} onClick={(e) => e.stopPropagation()}>
        <div className="drawer-head">
          <h2>{title}</h2>
          <button type="button" className="btn btn-ghost btn-sm" onClick={onClose}>
            닫기
          </button>
        </div>
        <div className="drawer-body">{children}</div>
      </div>
    </div>
  )
}

export function RowErrorTable({ errors }: { errors: RowError[] }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">행</th>
            <th scope="col">열</th>
            <th scope="col">코드</th>
            <th scope="col">사유</th>
          </tr>
        </thead>
        <tbody>
          {errors.map((e, i) => (
            <tr key={i}>
              <td>{e.row ?? e.row_no ?? '파일'}</td>
              <td>{e.field ?? '-'}</td>
              <td>{e.code ?? '-'}</td>
              <td>{e.message}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="page-header">
      <h1>{title}</h1>
      {children && <div className="page-header-actions">{children}</div>}
    </div>
  )
}
