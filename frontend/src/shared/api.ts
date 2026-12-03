export const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? 'http://localhost:8000'

export interface RowError {
  row?: number | null
  row_no?: number | null
  field?: string | null
  code?: string
  message: string
}

type ErrorBody = Record<string, unknown>

const DEFAULT_MESSAGES: Record<number, string> = {
  0: '서버에 연결할 수 없습니다.',
  401: '로그인이 필요합니다.',
  403: '접근 권한이 없습니다',
  404: '대상을 찾을 수 없습니다. 목록을 다시 조회하세요.',
  500: '서버 오류가 발생했습니다.',
}

export class ApiError extends Error {
  status: number
  code: string
  field?: string
  row?: number
  errors?: RowError[]
  traceId?: string
  body: ErrorBody

  constructor(status: number, body: ErrorBody) {
    const message = typeof body.message === 'string' && body.message ? body.message : DEFAULT_MESSAGES[status] ?? DEFAULT_MESSAGES[500]
    super(message)
    this.status = status
    this.body = body
    this.code = typeof body.code === 'string' ? body.code : `HTTP_${status}`
    this.field = typeof body.field === 'string' ? body.field : undefined
    this.row = typeof body.row === 'number' ? body.row : undefined
    this.errors = Array.isArray(body.errors) ? (body.errors as RowError[]) : undefined
    this.traceId = typeof body.trace_id === 'string' ? body.trace_id : undefined
  }
}

export function toApiError(e: unknown): ApiError {
  if (e instanceof ApiError) return e
  return new ApiError(0, { code: 'CLIENT_ERROR', message: e instanceof Error ? e.message : String(e) })
}

let unauthorizedHandler: (() => void) | null = null

export function setUnauthorizedHandler(fn: (() => void) | null) {
  unauthorizedHandler = fn
}

async function readErrorBody(res: Response): Promise<ErrorBody> {
  try {
    const json = await res.json()
    // FastAPI HTTPException(detail={...}) 형태로 내려와도 같은 구조로 다룬다.
    if (json && typeof json.detail === 'object' && json.detail !== null && !Array.isArray(json.detail)) return json.detail
    return json ?? {}
  } catch {
    return {}
  }
}

async function request(path: string, init: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(API_BASE + path, { method: 'POST', credentials: 'include', ...init })
  } catch {
    throw new ApiError(0, { code: 'NETWORK_ERROR' })
  }
  if (!res.ok) {
    const err = new ApiError(res.status, await readErrorBody(res))
    if (res.status === 401 && path !== '/api/auth/login') unauthorizedHandler?.()
    throw err
  }
  return res
}

export async function api<T>(path: string, body: object = {}): Promise<T> {
  const res = await request(path, {
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  return (await res.json()) as T
}

export async function upload<T>(path: string, form: FormData): Promise<T> {
  const res = await request(path, { body: form })
  return (await res.json()) as T
}

function fileNameFrom(disposition: string | null, fallback: string): string {
  if (!disposition) return fallback
  const star = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (star) return decodeURIComponent(star[1])
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1] : fallback
}

export async function download(path: string, body: object, fallbackName: string): Promise<void> {
  const res = await request(path, {
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = fileNameFrom(res.headers.get('Content-Disposition'), fallbackName)
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
