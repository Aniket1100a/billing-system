import { Lock, TrendingUp, IndianRupee, Package, Users, Truck } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api, pinLock } from '../api'
import { useAuth } from '../auth'
import { ErrorBox, Field, PageHeader, Input, Button, Card } from '../components/ui'

type Gate = 'checking' | 'locked' | 'open'

interface DashboardData {
  sales: { today: number; month: number; total: number }
  profit: { today: number; month: number; total: number }
  dues: { customers: number; suppliers: number }
  stock_value: number
  chart: { date: string; sales: number; profit: number }[]
  top_products: { name: string; qty: number; revenue: number }[]
  recent_bills: { id: number; bill_number: string; customer_name: string; grand_total: number; due_total: number; created_at: string }[]
}

export default function Reports() {
  const { user, refreshUser } = useAuth()
  const [gate, setGate] = useState<Gate>('checking')

  useEffect(() => {
    if (!pinLock.token) {
      setGate('locked')
      return
    }
    api('/reports/status/', { pin: true })
      .then(() => setGate('open'))
      .catch(() => {
        pinLock.clear()
        setGate('locked')
      })
  }, [])

  if (gate === 'checking') return null
  if (gate === 'open') return <ReportsDashboard />

  return user?.has_owner_pin
    ? <EnterPin onOpen={() => setGate('open')} />
    : <SetPin onDone={async () => { await refreshUser() }} />
}

function ReportsDashboard() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api<DashboardData>('/reports/dashboard/', { pin: true })
      .then(setData)
      .catch(err => setError(err.message))
  }, [])

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <div className="flex justify-between items-center pr-6">
        <PageHeader title="Owner Reports" subtitle="High-level financial overview" />
        <Button variant="ghost" className="text-slate-500 hover:text-slate-700" onClick={() => { pinLock.clear(); window.location.reload(); }}>
          <Lock size={16} className="mr-2" /> Lock Reports
        </Button>
      </div>

      <div className="px-4 md:px-6 space-y-6">
        <ErrorBox message={error} />

        {/* Top KPI row */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <MetricCard
            title="Today's Sales"
            value={`₹${data?.sales.today.toFixed(2) || '0.00'}`}
            icon={<IndianRupee />}
            color="blue"
          />
          <MetricCard
            title="Today's Profit"
            value={`₹${data?.profit.today.toFixed(2) || '0.00'}`}
            icon={<TrendingUp />}
            color="emerald"
          />
          <MetricCard
            title="Month Sales"
            value={`₹${data?.sales.month.toFixed(2) || '0.00'}`}
            icon={<TrendingUp />}
            color="indigo"
          />
          <MetricCard
            title="Month Profit"
            value={`₹${data?.profit.month.toFixed(2) || '0.00'}`}
            icon={<TrendingUp />}
            color="emerald"
          />
        </div>

        {/* Secondary KPIs */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

          <Card className="p-5 shadow-sm border-amber-200 bg-gradient-to-br from-amber-50 to-amber-100/50">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-amber-600 mb-1">Customer Dues</p>
                <h3 className="text-2xl font-bold text-amber-900">₹{data?.dues.customers.toFixed(2) || '0.00'}</h3>
                <p className="text-sm text-amber-700 mt-1">To collect</p>
              </div>
              <div className="p-3 bg-amber-200/50 text-amber-700 rounded-xl"><Users size={24} /></div>
            </div>
          </Card>

          <Card className="p-5 shadow-sm border-red-200 bg-gradient-to-br from-red-50 to-red-100/50">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-red-600 mb-1">Supplier Dues</p>
                <h3 className="text-2xl font-bold text-red-900">₹{data?.dues.suppliers.toFixed(2) || '0.00'}</h3>
                <p className="text-sm text-red-700 mt-1">To pay</p>
              </div>
              <div className="p-3 bg-red-200/50 text-red-700 rounded-xl"><Truck size={24} /></div>
            </div>
          </Card>

          <Card className="p-5 shadow-sm border-sky-200 bg-gradient-to-br from-sky-50 to-sky-100/50">
            <div className="flex items-start justify-between">
              <div>
                <p className="text-xs font-bold uppercase tracking-wider text-sky-600 mb-1">Stock Valuation</p>
                <h3 className="text-2xl font-bold text-sky-900">₹{data?.stock_value.toFixed(2) || '0.00'}</h3>
                <p className="text-sm text-sky-700 mt-1">Current assets</p>
              </div>
              <div className="p-3 bg-sky-200/50 text-sky-700 rounded-xl"><Package size={24} /></div>
            </div>
          </Card>

        </div>

        {/* 7-Day Performance Bar Chart */}
        {data?.chart && data.chart.length > 0 && (
          <Card className="p-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between mb-6 gap-2">
              <div>
                <h3 className="font-bold text-slate-900 text-lg">Sales & Revenue - Last 7 Days</h3>
                <p className="text-xs text-slate-500">Daily sales trend over the past week</p>
              </div>
              <div className="text-sm font-semibold text-slate-700 bg-slate-100 px-3 py-1.5 rounded-lg w-fit">
                7-Day Total: <span className="text-blue-600 font-bold">₹{data.chart.reduce((sum, d) => sum + d.sales, 0).toFixed(2)}</span>
              </div>
            </div>

            <div className="h-56 flex items-end justify-between gap-3 pt-6 pb-2 px-2 bg-slate-50/50 rounded-xl border border-slate-100">
              {data.chart.map((day, i) => {
                const maxSales = Math.max(...data.chart.map(d => d.sales), 1)
                const pct = (day.sales / maxSales) * 100
                const heightPct = day.sales > 0 ? `${Math.max(pct, 8)}%` : '6px'

                return (
                  <div key={i} className="flex-1 flex flex-col justify-end items-center gap-2 group h-full relative">
                    {/* Tooltip */}
                    <div className="absolute -top-10 left-1/2 -translate-x-1/2 bg-slate-900 text-white text-[11px] py-1 px-2.5 rounded-md opacity-0 group-hover:opacity-100 transition-all pointer-events-none z-10 whitespace-nowrap shadow-lg">
                      <div className="font-bold">₹{day.sales.toFixed(2)}</div>
                      <div className="text-[10px] text-emerald-400">Profit: ₹{day.profit.toFixed(2)}</div>
                    </div>

                    {/* Value label above bar */}
                    {day.sales > 0 && (
                      <span className="text-[10px] font-bold text-slate-600 transition-opacity">
                        ₹{day.sales >= 1000 ? `${(day.sales / 1000).toFixed(1)}k` : day.sales.toFixed(0)}
                      </span>
                    )}

                    {/* Bar */}
                    <div
                      className={`w-full max-w-[48px] rounded-t-md transition-all duration-300 ${
                        day.sales > 0
                          ? 'bg-gradient-to-t from-blue-600 to-indigo-500 shadow-md group-hover:from-blue-500 group-hover:to-indigo-400'
                          : 'bg-slate-200'
                      }`}
                      style={{ height: heightPct }}
                    />

                    {/* Date label */}
                    <span className="text-[11px] font-semibold text-slate-500 mt-1">{day.date}</span>
                  </div>
                )
              })}
            </div>
          </Card>
        )}

        {/* Analytics Breakdown: Top Selling Products & Recent Invoices */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Top Selling Products */}
          <Card className="p-5">
            <h3 className="font-bold text-slate-900 text-base mb-4">Top Selling Products (This Month)</h3>
            {!data?.top_products || data.top_products.length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">No product sales recorded this month.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {data.top_products.map((p, idx) => (
                  <div key={idx} className="flex items-center justify-between py-3 first:pt-0 last:pb-0">
                    <div className="flex items-center gap-3">
                      <div className="flex h-7 w-7 items-center justify-center rounded-md bg-blue-50 text-blue-600 font-bold text-xs">
                        #{idx + 1}
                      </div>
                      <span className="font-medium text-slate-800 text-sm">{p.name}</span>
                    </div>
                    <div className="text-right">
                      <span className="block font-bold text-slate-900 text-sm">₹{p.revenue.toFixed(2)}</span>
                      <span className="block text-[11px] text-slate-400">{p.qty.toFixed(2)} units sold</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Recent Invoices */}
          <Card className="p-5">
            <h3 className="font-bold text-slate-900 text-base mb-4">Recent Invoices</h3>
            {!data?.recent_bills || data.recent_bills.length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">No invoices generated yet.</p>
            ) : (
              <div className="divide-y divide-slate-100">
                {data.recent_bills.map((b) => (
                  <div key={b.id} className="flex items-center justify-between py-3 first:pt-0 last:pb-0">
                    <div>
                      <span className="block font-semibold text-slate-900 text-sm">{b.bill_number}</span>
                      <span className="block text-[11px] text-slate-500">{b.customer_name} • {b.created_at}</span>
                    </div>
                    <div className="text-right">
                      <span className="block font-bold text-slate-900 text-sm">₹{b.grand_total.toFixed(2)}</span>
                      {b.due_total > 0 ? (
                        <span className="inline-block text-[10px] font-bold text-amber-600 bg-amber-50 px-2 py-0.5 rounded border border-amber-200">
                          Due: ₹{b.due_total.toFixed(2)}
                        </span>
                      ) : (
                        <span className="inline-block text-[10px] font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                          Paid
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}

function MetricCard({ title, value, icon, color }: { title: string, value: string, icon: any, color: 'blue' | 'emerald' | 'indigo' | 'amber' }) {
  const colors = {
    blue: 'bg-blue-50 text-blue-600 border-blue-100',
    emerald: 'bg-emerald-50 text-emerald-600 border-emerald-100',
    indigo: 'bg-indigo-50 text-indigo-600 border-indigo-100',
    amber: 'bg-amber-50 text-amber-600 border-amber-100'
  }
  return (
    <Card className="p-5 shadow-sm border-slate-200">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">{title}</p>
          <h3 className="text-2xl font-bold text-slate-900">{value}</h3>
        </div>
        <div className={`p-3 rounded-xl ${colors[color]}`}>{icon}</div>
      </div>
    </Card>
  )
}

function EnterPin({ onOpen }: { onOpen: () => void }) {
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const res = await api<{ pin_token: string; expires_in_seconds: number }>('/auth/owner-pin/verify/', {
        method: 'POST', body: { pin },
      })
      pinLock.set(res.pin_token, res.expires_in_seconds)
      onOpen()
    } catch (err) {
      setPin('')
      setError(err instanceof Error ? err.message : 'Incorrect PIN. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-[80vh] items-center justify-center p-4 animate-in fade-in zoom-in-95 duration-300">
      <Card className="w-full max-w-sm p-8 text-center shadow-xl shadow-slate-200/50">
        <div className="mx-auto mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-violet-100 text-violet-600">
          <Lock size={32} />
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 mb-2">Owner Area</h1>
        <p className="text-slate-500 mb-6 text-sm">Please enter your PIN to view reports.</p>

        <form onSubmit={submit} className="space-y-6">
          <ErrorBox message={error} />
          <Input
            className="text-center text-3xl font-bold tracking-[0.5em] h-16 px-2"
            type="password"
            inputMode="numeric"
            maxLength={6}
            autoFocus
            value={pin}
            onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
            aria-label="Owner PIN"
          />
          <Button className="w-full" size="lg" disabled={busy || pin.length < 4}>
            {busy ? 'Unlocking...' : 'Unlock'}
          </Button>
        </form>
      </Card>
    </div>
  )
}

function SetPin({ onDone }: { onDone: () => Promise<void> }) {
  const [password, setPassword] = useState('')
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/auth/owner-pin/set/', { method: 'POST', body: { password, new_pin: pin } })
      await onDone()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the PIN.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-[80vh] items-center justify-center p-4 animate-in fade-in zoom-in-95 duration-300">
      <Card className="w-full max-w-md p-8 shadow-xl shadow-slate-200/50">
        <div className="mb-6 flex flex-col items-center text-center">
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-sky-100 text-sky-600">
            <Lock size={28} />
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Set Owner PIN</h1>
          <p className="mt-2 text-slate-500 text-sm">Create a 4 to 6 digit PIN to protect your profit and sales reports.</p>
        </div>

        <form onSubmit={submit} className="space-y-5">
          <ErrorBox message={error} />
          <Field label="Your Login Password">
            <Input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>
          <Field label="New PIN (4 to 6 digits)">
            <Input
              type="password"
              inputMode="numeric"
              maxLength={6}
              value={pin}
              className="font-mono text-xl tracking-[0.2em]"
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ''))}
            />
          </Field>
          <Button className="w-full mt-2" size="lg" disabled={busy || !password || pin.length < 4}>
            {busy ? 'Saving...' : 'Save Secure PIN'}
          </Button>
        </form>
      </Card>
    </div>
  )
}
