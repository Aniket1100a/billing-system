// Small fetch wrapper: adds the JWT, refreshes it once if it expired, and turns
// server errors into one readable message for the UI.

const BASE = '/api'
const ACCESS = 'access_token'
const REFRESH = 'refresh_token'
const PIN_TOKEN = 'owner_pin_token'
const PIN_EXPIRY = 'owner_pin_expiry'

export type Role = 'OWNER' | 'STAFF'

export interface User {
  id: number
  username: string
  first_name: string
  last_name: string
  role: Role
  has_owner_pin: boolean
}

export interface Category {
  id: number
  name: string
  product_count: number
}

export interface Product {
  id: number
  name: string
  category: number
  category_name: string
  base_unit: string
  sub_pack_unit: string | null
  sub_conversion_factor: string
  pack_unit: string | null
  conversion_factor: string
  current_stock_base_units: string
  stock_display: string
  min_stock_threshold: string
  is_low_stock: boolean
  is_active: boolean
}

export interface Customer {
  id: number
  name: string
  phone: string
  address: string
  gstin: string
  current_due_balance: string
  created_at: string
}

export interface Supplier {
  id: number
  name: string
  phone: string
  address: string
  gstin: string
  current_due_balance: string
  created_at: string
}

export interface Page<T> {
  count: number
  results: T[]
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

// ---- token storage ----
export const tokens = {
  get access() { return localStorage.getItem(ACCESS) },
  get refresh() { return localStorage.getItem(REFRESH) },
  set(access: string, refresh?: string) {
    localStorage.setItem(ACCESS, access)
    if (refresh) localStorage.setItem(REFRESH, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS)
    localStorage.removeItem(REFRESH)
    pinLock.clear()
  },
}

// The Owner-PIN unlock token lives only in this browser tab (sessionStorage).
export const pinLock = {
  get token(): string | null {
    const expiry = Number(sessionStorage.getItem(PIN_EXPIRY) || 0)
    if (!expiry || Date.now() > expiry) {
      pinLock.clear()
      return null
    }
    return sessionStorage.getItem(PIN_TOKEN)
  },
  set(token: string, seconds: number) {
    sessionStorage.setItem(PIN_TOKEN, token)
    sessionStorage.setItem(PIN_EXPIRY, String(Date.now() + seconds * 1000))
  },
  clear() {
    sessionStorage.removeItem(PIN_TOKEN)
    sessionStorage.removeItem(PIN_EXPIRY)
  },
}

function messageFrom(data: unknown, fallback: string): string {
  if (!data) return fallback
  if (typeof data === 'string') return data
  if (Array.isArray(data)) return data.map(String).join(' ')
  if (typeof data === 'object') {
    const obj = data as Record<string, unknown>
    if (typeof obj.detail === 'string') return obj.detail
    // Field errors like { phone: ["..."] } -> "phone: ..."
    return Object.entries(obj)
      .map(([field, msg]) => `${field.replace(/_/g, ' ')}: ${messageFrom(msg, '')}`)
      .join('  ')
  }
  return fallback
}

let refreshing: Promise<boolean> | null = null

async function tryRefresh(): Promise<boolean> {
  if (!tokens.refresh) return false
  refreshing ??= fetch(`${BASE}/auth/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  })
    .then(async (res) => {
      if (!res.ok) return false
      const data = await res.json()
      tokens.set(data.access, data.refresh)
      return true
    })
    .catch(() => false)
    .finally(() => { refreshing = null })
  return refreshing
}

export async function api<T = unknown>(
  path: string,
  options: { method?: string; body?: unknown; auth?: boolean; pin?: boolean } = {},
): Promise<T> {
  const { method = 'GET', body, auth = true, pin = false } = options

  const send = () => {
    const headers: Record<string, string> = {}
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`
    if (pin && pinLock.token) headers['X-Owner-Pin-Token'] = pinLock.token
    return fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  }

  let res: Response
  try {
    res = await send()
    if (res.status === 401 && auth && (await tryRefresh())) res = await send()
  } catch {
    throw new ApiError('Cannot reach the server. Please check that it is running.', 0)
  }

  if (res.status === 401 && auth) {
    tokens.clear()
    window.dispatchEvent(new Event('auth-expired'))
  }

  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(messageFrom(data, `Something went wrong (${res.status}).`), res.status)
  return data as T
}
