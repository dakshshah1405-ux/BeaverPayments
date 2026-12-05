// Thin client for the BeaverPayments REST API.

export type Role = 'treasurer' | 'officer' | 'member' | 'adviser' | 'viewer'

export interface Me {
  id: number
  name: string
  role: Role
  org: { id: number; name: string; adviser_limit_cents: number }
  ai_available: boolean
}

export interface LineItemView {
  id: number
  category: string
  planned_cents: number
  spent_cents: number
  remaining_cents: number
}

export interface BudgetView {
  id: number
  semester: string
  status: string
  line_items: LineItemView[]
  planned_cents: number
  spent_cents: number
}

export interface FlagView {
  id: number
  kind: 'violation' | 'question'
  source: 'agent' | 'rules'
  status: 'open' | 'accepted' | 'dismissed'
  message: string
  rule_code: string | null
  rule_title: string | null
  handbook_ref: string | null
  item_id: number | null
  reason: string | null
}

export interface RequestItemView {
  id?: number
  category: string
  description: string
  vendor: string
  amount_cents: number
  has_quote: boolean
}

export interface RequestView {
  id: number
  event_name: string
  event_date: string
  expected_attendance: number
  open_to_all_students: boolean
  total_program_cost_cents: number
  asa_balance_cents: number
  budget_id: number | null
  status: 'draft' | 'ready'
  requested_cents: number
  validated_at: string | null
  items: RequestItemView[]
  flags: FlagView[]
  can_export: boolean
}

export interface ExpenseView {
  id: number
  amount_cents: number
  description: string
  status: 'pending' | 'waiting_adviser' | 'approved' | 'rejected'
  over_budget: boolean
  reject_reason: string | null
  created_at: string
  line_item: { id: number; category: string }
  submitted_by: { id: number; name: string }
  receipt: { id: number; store: string | null; total_cents: number | null; purchase_date: string | null } | null
  approvals: { by: string; role: string; decision: string; reason: string | null; at: string }[]
  audit_flags?: string[]
  adviser_wait?: { days: number; reminded_at: string | null }  // UC-04: waiting for adviser sign-off
}

export interface Suggestion {
  suggestion_id: number
  category: string
  amount: number
  reason: string
}

const TOKEN_KEY = 'clubledger_token'

export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(t: string | null) {
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable: stay signed in for this tab only */
  }
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown, raw = false): Promise<T> {
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let payload: BodyInit | undefined
  if (body instanceof FormData) payload = body
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }
  const res = await fetch(`/api${path}`, { method, headers, body: payload })
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
    } catch {
      /* not JSON */
    }
    if (res.status === 401) setToken(null)
    throw new ApiError(res.status, msg)
  }
  return (raw ? res.blob() : res.json()) as Promise<T>
}

export const api = {
  get: <T,>(p: string) => request<T>('GET', p),
  post: <T,>(p: string, b?: unknown) => request<T>('POST', p, b ?? {}),
  put: <T,>(p: string, b: unknown) => request<T>('PUT', p, b),
  del: <T,>(p: string) => request<T>('DELETE', p),
  upload: <T,>(p: string, f: File) => {
    const fd = new FormData()
    fd.append('file', f)
    return request<T>('POST', p, fd)
  },
  blob: (p: string) => request<Blob>('GET', p, undefined, true),
}

export const money = (cents: number | null | undefined) =>
  cents == null ? '—' : (cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' })

export const toCents = (dollars: string | number) => Math.round(Number(dollars || 0) * 100)
