export type Area = 'USER' | 'ADMIN'
export type Action = 'ACCESS' | 'VIEW' | 'CREATE' | 'UPDATE' | 'DOWNLOAD' | 'APPLY'
export const ACTIONS: Action[] = ['ACCESS', 'VIEW', 'CREATE', 'UPDATE', 'DOWNLOAD', 'APPLY']

export interface Role {
  id?: number
  code: string
  name: string
  level: number
  manageable?: boolean
}

export interface User {
  id: number
  login_id: string
  display_name: string
  email: string
  phone: string | null
  role: Role
  is_active: boolean
  signup_source: 'SELF' | 'ADMIN' | string
  created_at: string
}

export interface Menu {
  id?: number
  code: string
  area: Area
  name: string
  path: string
  sort_order: number
  is_active?: boolean
}

export type Permissions = Record<string, string[]>

export interface AuthPayload {
  user: User
  menus: Menu[]
  permissions: Permissions
}

export interface Meta {
  period_start: string | null
  period_end: string | null
  unit: string
  uploaded_at: string | null
  file_name: string | null
  has_any_result: boolean
  has_period_result: boolean
}

export interface Period {
  period_start: string
  period_end: string
  uploaded_at: string
  file_name: string
}

export interface PeriodsResponse {
  has_any_result: boolean
  items: Period[]
}

export interface Region {
  region_id: string
  region_name: string
  station_count: number
}

export interface HourlyRow {
  hour_start: string
  checkout_count: number
  return_count: number
  net_outflow_count: number
}

export interface StationRow {
  rank?: number
  station_id: string
  station_name: string
  region_id: string
  region_name: string
  capacity: number
  checkout_count: number
  return_count: number
  net_outflow_count: number
  is_candidate: boolean
}

export interface Paged<T> {
  total: number
  page?: number
  size?: number
  items: T[]
}

export type InspectionStatus = 'RECEIVED' | 'REVIEWING' | 'DONE' | 'ON_HOLD'

export interface Person {
  id: number
  login_id: string
  display_name: string
}

export interface InspectionItem {
  id: number
  station_id: string
  station_name: string
  period_start: string
  period_end: string
  net_outflow_count: number | null
  reason: string
  status: InspectionStatus
  status_name?: string
  relocation_qty: number | null
  result_note: string | null
  handled_by_name: string | null
  handled_at: string | null
  version: number
  created_at: string
  requester: Person
}

export interface LogEntry {
  id?: number
  created_at: string
  [key: string]: unknown
}

export interface InspectionDetail extends InspectionItem {
  logs?: LogEntry[]
  allowed_transitions?: (string | { code?: string; to_status?: string; name?: string })[]
}

export interface SavedFilterValue {
  period_start?: string | null
  region_id?: string | null
  station_id?: string | null
  q?: string | null
  candidate_only?: boolean
  sort?: string | null
  order?: string | null
}

export interface SavedFilter {
  id: number
  name: string
  filter: SavedFilterValue
  created_at: string
}
