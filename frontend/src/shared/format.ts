import type { Role } from './types'

export const SERVICE_NAME = '공공자전거 대여소 재배치'
export const DATA_NOTE = '서울시 공공자전거 실측 발췌 표본(2026-06-01 출근 시간). updated_at은 교육용 생성 값입니다.'

export function num(n: number | null | undefined): string {
  return n == null ? '-' : n.toLocaleString('ko-KR')
}

export function signed(n: number | null | undefined): string {
  if (n == null) return '-'
  if (n > 0) return `+${num(n)}`
  if (n < 0) return `−${num(-n)}`
  return '0'
}

export function signClass(n: number | null | undefined): string {
  if (n == null || n === 0) return ''
  return n > 0 ? 'pos' : 'neg'
}

export const hourLabel = (dt: string) => dt.slice(11, 16)

const pad = (n: number) => String(n).padStart(2, '0')

export function addHours(dt: string, hours: number): string {
  const [d, t] = dt.split(' ')
  const [y, mo, da] = d.split('-').map(Number)
  const [h, mi, s] = t.split(':').map(Number)
  const x = new Date(Date.UTC(y, mo - 1, da, h + hours, mi, s))
  return `${x.getUTCFullYear()}-${pad(x.getUTCMonth() + 1)}-${pad(x.getUTCDate())} ${pad(x.getUTCHours())}:${pad(x.getUTCMinutes())}:${pad(x.getUTCSeconds())}`
}

export function hourStarts(start: string, end: string): string[] {
  const out: string[] = []
  for (let cur = start; cur < end && out.length < 48; cur = addHours(cur, 1)) out.push(cur)
  return out
}

export function fromLocalInput(v: string): string | null {
  if (!v) return null
  const s = v.replace('T', ' ')
  return s.length === 16 ? `${s}:00` : s.slice(0, 19)
}

export const STATUS_NAMES: Record<string, string> = {
  RECEIVED: '접수',
  REVIEWING: '검토 중',
  DONE: '완료',
  ON_HOLD: '보류',
}

export const ROLE_OPTIONS: Role[] = [
  { code: 'SUPER_ADMIN', name: '최고관리자', level: 1 },
  { code: 'MID_ADMIN', name: '중간관리자', level: 2 },
  { code: 'ADMIN', name: '일반 관리자', level: 3 },
  { code: 'USER', name: '사용자', level: 4 },
]

export const SIGNUP_SOURCE: Record<string, string> = { SELF: '직접 가입', ADMIN: '관리자 등록' }

export const ACTION_NAMES: Record<string, string> = {
  ACCESS: '메뉴 접근',
  VIEW: '조회',
  CREATE: '등록',
  UPDATE: '수정',
  DOWNLOAD: '다운로드',
  APPLY: '파일 반영',
}

// 응답 필드가 문자열 또는 {name, display_name, code} 객체 어느 쪽으로 와도 표시할 수 있게 한다.
export function label(x: unknown): string {
  if (x == null || x === '') return '-'
  if (typeof x === 'string' || typeof x === 'number' || typeof x === 'boolean') return String(x)
  if (typeof x === 'object') {
    const o = x as Record<string, unknown>
    const name = o.display_name ?? o.name ?? o.login_id ?? o.code
    if (name != null) {
      const id = o.login_id && o.display_name ? ` (${o.login_id})` : ''
      return `${String(name)}${id}`
    }
  }
  return JSON.stringify(x)
}

export function buildQuery(params: Record<string, string | number | boolean | null | undefined>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined || v === '' || v === false) continue
    sp.set(k, v === true ? '1' : String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export function normalizePhone(v: string): string | null {
  const s = v.replace(/[\s-]/g, '')
  return s ? s : null
}
