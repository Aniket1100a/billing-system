// Small fetch wrapper: adds the JWT, refreshes it once if it expired, and turns
// server errors into one readable message for the UI.
import { writeBlobToDirectory } from './pdfFolder'
import type { WritableDirectoryHandle } from './pdfFolder'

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

async function authedFetch(
  path: string,
  options: { method?: string; headers?: Record<string, string>; body?: BodyInit; auth?: boolean; pin?: boolean; cache?: RequestCache } = {},
): Promise<Response> {
  const { method = 'GET', headers: extraHeaders = {}, body, auth = true, pin = false, cache } = options

  const send = () => {
    const headers: Record<string, string> = { ...extraHeaders }
    if (auth && tokens.access) headers.Authorization = `Bearer ${tokens.access}`
    if (pin && pinLock.token) headers['X-Owner-Pin-Token'] = pinLock.token
    return fetch(`${BASE}${path}`, { method, headers, body, cache })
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

  return res
}

export async function api<T = unknown>(
  path: string,
  options: { method?: string; body?: unknown; auth?: boolean; pin?: boolean } = {},
): Promise<T> {
  const { method = 'GET', body, auth = true, pin = false } = options
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  const res = await authedFetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    auth,
    pin,
  })

  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(messageFrom(data, `Something went wrong (${res.status}).`), res.status)
  return data as T
}

export interface BillShareTarget {
  id: number
  bill_number: string
  customer_name: string
  customer_phone?: string
  grand_total: string
  paid_total?: string
  due_total: string
}

export type ShareBillResult =
  | { status: 'downloaded'; whatsappUrl: string; popupBlocked: boolean; filename: string; savedToFolder: string | null }
  | { status: 'cancelled' }

export async function fetchBillPdf(billId: number): Promise<Blob> {
  const response = await authedFetch(`/billing/bills/${billId}/pdf/`, { cache: 'no-store' })
  if (!response.ok) throw new ApiError('Could not generate the bill PDF.', response.status)
  return response.blob()
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

async function saveBillPdf(
  blob: Blob,
  filename: string,
  folderHandle?: WritableDirectoryHandle | null,
): Promise<string | null> {
  if (folderHandle) {
    try {
      await writeBlobToDirectory(folderHandle, filename, blob)
      return folderHandle.name
    } catch {
      // Fall back to browser download if folder write fails
    }
  }
  triggerBlobDownload(blob, filename)
  return null
}

export async function downloadBillPdf(
  billId: number,
  billNumber: string,
  folderHandle?: WritableDirectoryHandle | null,
): Promise<{ filename: string; savedToFolder: string | null }> {
  const blob = await fetchBillPdf(billId)
  const filename = `${billNumber}.pdf`
  const savedToFolder = await saveBillPdf(blob, filename, folderHandle)
  return { filename, savedToFolder }
}

export interface ShopProfile {
  shop_name: string
  phone: string
  address: string
  gstin: string
}

export async function fetchShopProfile(): Promise<ShopProfile | null> {
  try {
    return await api<ShopProfile>('/auth/settings/')
  } catch {
    return null
  }
}

export function buildBillWhatsAppText(bill: BillShareTarget, shop?: ShopProfile | null): string {
  const grandTotal = parseFloat(bill.grand_total).toFixed(2)
  const paidTotal = parseFloat(bill.paid_total || '0').toFixed(2)
  const dueVal = Math.max(0, parseFloat(bill.due_total || '0'))
  const dueTotal = dueVal.toFixed(2)
  const shopName = shop?.shop_name?.trim()
  const shopPhone = shop?.phone?.trim()

  const lines: string[] = []
  if (shopName) {
    lines.push(`*${shopName}*`, '')
  }

  lines.push(
    `Dear ${bill.customer_name},`,
    `Thank you for your business! Please find your invoice *${bill.bill_number}* attached.`,
    '',
    `*Bill Summary:*`,
    `- Total Amount: Rs. ${grandTotal}`,
    `- Amount Paid: Rs. ${paidTotal}`,
    dueVal > 0 ? `- Balance Due: Rs. ${dueTotal}` : `- Balance Due: Rs. 0.00 (Paid in Full)`,
    '',
  )

  if (shopName) {
    lines.push(`Regards,`, `*${shopName}*`)
    if (shopPhone) lines.push(`Contact: ${shopPhone}`)
  } else {
    lines.push('Thank you!')
  }

  return lines.join('\n')
}

export function buildWhatsAppUrl(phone: string | undefined, text: string): string {
  const digits = (phone || '').replace(/\D/g, '')
  const normalizedPhone = digits ? (digits.length === 10 ? `91${digits}` : digits) : ''
  const encodedText = encodeURIComponent(text)
  return normalizedPhone
    ? `https://wa.me/${normalizedPhone}?text=${encodedText}`
    : `https://wa.me/?text=${encodedText}`
}

export async function shareBillPdfOnWhatsApp(
  bill: BillShareTarget,
  folderHandle?: WritableDirectoryHandle | null,
): Promise<ShareBillResult> {
  const [blob, shop] = await Promise.all([
    fetchBillPdf(bill.id),
    fetchShopProfile(),
  ])
  const filename = `${bill.bill_number}.pdf`
  const text = buildBillWhatsAppText(bill, shop)

  const savedToFolder = await saveBillPdf(blob, filename, folderHandle)
  const whatsappUrl = buildWhatsAppUrl(bill.customer_phone, text)
  const popup = window.open(whatsappUrl, '_blank', 'noopener,noreferrer')
  return {
    status: 'downloaded',
    whatsappUrl,
    popupBlocked: !popup,
    filename,
    savedToFolder,
  }
}
