import type { ReactNode } from 'react'
import { useState } from 'react'
import { AlertCircle, CheckCircle2, ExternalLink, X } from 'lucide-react'
import type { ShareBillResult } from '../api'

export function ShareStatusBanner({
  result,
  onDismiss,
}: {
  result: ShareBillResult | null
  onDismiss: () => void
}) {
  if (!result || result.status === 'cancelled') return null

  return (
    <div
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 ring-1 ring-emerald-600/20"
      role="status"
    >
      <div className="flex items-start gap-2.5">
        <CheckCircle2 size={16} className="text-emerald-600 shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          {result.savedToFolder
            ? `Saved ${result.filename} to folder "${result.savedToFolder}" and opened WhatsApp. Attach this PDF in the chat and send.`
            : `Downloaded ${result.filename} and opened WhatsApp. Attach this PDF in the chat and send.`}
        </p>
      </div>
      <div className="flex items-center gap-2 ml-auto">
        <a
          href={result.whatsappUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-emerald-700"
        >
          {result.popupBlocked ? 'Open WhatsApp' : 'Reopen WhatsApp'}
          <ExternalLink size={12} />
        </a>
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notice"
          className="rounded p-1 text-emerald-700 hover:bg-emerald-100"
        >
          <X size={14} />
        </button>
      </div>
    </div>
  )
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 px-4 pt-5 pb-4 md:px-6">
      <div className="flex flex-col gap-0.5">
        <h1 className="text-xl font-bold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="text-slate-500 text-sm">{subtitle}</p>}
      </div>
      {children && <div className="flex items-center gap-2.5">{children}</div>}
    </div>
  )
}

export function ErrorBox({ message, className = '' }: { message: string, className?: string }) {
  if (!message) return null
  return (
    <div className={`flex items-start gap-2.5 rounded-lg bg-red-50 p-3 text-sm text-red-800 ring-1 ring-red-600/20 ${className}`} role="alert">
      <AlertCircle size={16} className="text-red-600 shrink-0 mt-0.5" />
      <p className="leading-relaxed">{message}</p>
    </div>
  )
}

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost'
  size?: 'sm' | 'md' | 'lg'
}) {
  const base = "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-all focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-1 disabled:opacity-50 disabled:pointer-events-none active:scale-[0.98]"

  const variants = {
    primary: "bg-sky-600 text-white hover:bg-sky-700 shadow-sm",
    secondary: "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50 hover:text-slate-900 shadow-sm",
    danger: "bg-red-600 text-white hover:bg-red-700 shadow-sm",
    ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
  }

  const sizes = {
    sm: "h-7 px-2.5 text-xs",
    md: "h-9 px-3.5 text-sm",
    lg: "h-10 px-5 text-sm font-semibold"
  }

  return (
    <button className={`${base} ${variants[variant]} ${sizes[size]} ${className}`} {...props}>
      {children}
    </button>
  )
}

export function Input({ className = '', ...props }: React.InputHTMLAttributes<HTMLInputElement | HTMLSelectElement>) {
  return (
    <input
      className={`w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 placeholder:text-slate-400 outline-none transition-all focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 disabled:bg-slate-50 disabled:text-slate-500 ${className}`}
      {...props}
    />
  )
}

export function Select({ className = '', ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={`w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 outline-none transition-all focus:border-sky-500 focus:ring-2 focus:ring-sky-500/20 disabled:bg-slate-50 disabled:text-slate-500 ${className}`}
      {...props}
    />
  )
}

export function Field({ label, children, hint, error }: { label: string; children: ReactNode; hint?: string; error?: string }) {
  return (
    <label className="block w-full space-y-1">
      <span className="block text-xs font-semibold text-slate-700">{label}</span>
      {children}
      {error ? (
        <span className="block text-xs text-red-500">{error}</span>
      ) : hint ? (
        <span className="block text-xs text-slate-500">{hint}</span>
      ) : null}
    </label>
  )
}

export function Card({ className = '', children }: { className?: string, children: ReactNode }) {
  return (
    <div className={`overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {children}
    </div>
  )
}

export function Badge({ children, variant = 'default', className = '' }: { children: ReactNode, variant?: 'default' | 'danger' | 'success' | 'warning', className?: string }) {
  const variants = {
    default: "bg-slate-100 text-slate-700 border-slate-200",
    danger: "bg-red-50 text-red-700 border-red-200",
    success: "bg-emerald-50 text-emerald-700 border-emerald-200",
    warning: "bg-amber-50 text-amber-700 border-amber-200"
  }
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold tracking-wide ${variants[variant]} ${className}`}>
      {children}
    </span>
  )
}

export function ComingSoon({ title, phase, note }: { title: string; phase: number; note: string }) {
  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
      <PageHeader title={title} />
      <div className="mx-4 mt-4 flex min-h-[300px] flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/50 p-6 text-center md:mx-6">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-sky-100 text-sky-600">
          <span className="text-xl font-bold">{phase}</span>
        </div>
        <h2 className="mb-1.5 text-lg font-bold text-slate-900">Coming Soon</h2>
        <p className="max-w-md text-sm text-slate-500">{note}</p>
      </div>
    </div>
  )
}

// Keep these for backward compatibility if any file still uses them before we migrate
export const inputClass = 'w-full rounded-lg border border-slate-300 bg-white px-3 py-2 outline-none focus:border-sky-500 focus:ring-2 focus:ring-sky-200 text-sm'
export const buttonClass = 'rounded-lg bg-sky-600 px-4 py-2 text-sm font-medium text-white hover:bg-sky-700 disabled:opacity-50'

export function PaymentModal({ maxAmount, entityName, title, onConfirm, onCancel, busy, error }: {
  maxAmount: number, entityName: string, title: string,
  onConfirm: (amount: string, mode: string) => void, onCancel: () => void, busy: boolean, error: string
}) {
  const [amount, setAmount] = useState(maxAmount.toFixed(2))
  const [mode, setMode] = useState('CASH')

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/50 backdrop-blur-sm flex justify-center items-center p-4">
      <Card className="w-full max-w-sm p-6 flex flex-col shadow-2xl animate-in zoom-in-95 duration-200 bg-white">
        <div className="flex justify-between items-start mb-4">
          <div>
            <h2 className="text-lg font-bold text-slate-900">{title}</h2>
            <p className="text-sm font-semibold text-slate-500 mt-1">{entityName}</p>
            <p className="text-xs text-slate-400 mt-0.5">Total Pending: ₹{maxAmount.toFixed(2)}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={onCancel} className="h-8 w-8 p-0 text-slate-400 hover:bg-slate-200">
            <X size={18} />
          </Button>
        </div>

        <ErrorBox message={error} className="mb-4" />

        <div className="space-y-4">
          <Field label="Amount (₹)">
            <Input
              type="number" step="0.01" min="0.01" max={maxAmount}
              value={amount} onChange={(e) => {
                const val = parseFloat(e.target.value)
                if (val < 0) setAmount('0.01')
                else setAmount(e.target.value)
              }} required
              autoFocus
              className="text-lg font-bold"
            />
          </Field>

          <Field label="Payment Mode">
            <Select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="CASH">Cash</option>
              <option value="UPI">UPI</option>
              <option value="BANK">Bank Transfer</option>
            </Select>
          </Field>
        </div>

        <div className="mt-6 flex justify-end">
          <Button
            className="w-full" size="lg"
            onClick={() => onConfirm(amount, mode)}
            disabled={busy || !amount || parseFloat(amount) <= 0 || parseFloat(amount) > maxAmount}
          >
            {busy ? 'Processing...' : 'Confirm'}
          </Button>
        </div>
      </Card>
    </div>
  )
}
