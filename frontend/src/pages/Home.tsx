import { AlertTriangle, BarChart3, Lock, PackagePlus, ReceiptText, Users, ChevronRight, Wallet, IndianRupee, TrendingUp, Truck, Package } from 'lucide-react'
import type { ComponentType } from 'react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Product, Customer, Page } from '../api'
import { useAuth } from '../auth'
import { PageHeader, Card, Badge } from '../components/ui'

interface HomeSummary {
  today_sales: number
  month_sales: number
  customer_dues: number
  supplier_dues: number
  stock_value: number
}

interface BigButton {
  to: string
  label: string
  hint?: string
  color: string
  icon: ComponentType<{ size?: number }>
  ownerOnly?: boolean
}

const BUTTONS: BigButton[] = [
  { to: '/billing', label: 'New Bill', hint: 'F2', color: 'from-emerald-500 to-emerald-600 shadow-emerald-500/20', icon: ReceiptText },
  { to: '/stock', label: 'Add Stock', color: 'from-sky-500 to-sky-600 shadow-sky-500/20', icon: PackagePlus },
  { to: '/customers', label: 'Customers', color: 'from-amber-500 to-amber-600 shadow-amber-500/20', icon: Users },
  { to: '/reports', label: 'Reports', color: 'from-violet-500 to-violet-600 shadow-violet-500/20', icon: BarChart3, ownerOnly: true },
]

export default function HomePage() {
  const { user } = useAuth()
  const [low, setLow] = useState<Product[]>([])
  const [dues, setDues] = useState<Customer[]>([])
  const [summary, setSummary] = useState<HomeSummary | null>(null)

  useEffect(() => {
    api<Product[]>('/inventory/products/low-stock/').then(setLow).catch(() => setLow([]))
    api<Page<Customer>>('/billing/customers/?with_dues=1')
      .then((res) => setDues(res.results.slice(0, 5)))
      .catch(() => setDues([]))
    api<HomeSummary>('/billing/home-summary/')
      .then(setSummary)
      .catch(() => {})
  }, [])

  const buttons = BUTTONS.filter((b) => !b.ownerOnly || user?.role === 'OWNER')

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 pb-8">
      <PageHeader
        title={`Welcome back, ${user?.first_name || user?.username}!`}
        subtitle="Here's what's happening with your store today."
      />

      <div className="grid grid-cols-2 gap-3 px-4 py-2 md:px-6 lg:grid-cols-4">
        {buttons.map(({ to, label, hint, color, icon: Icon, ownerOnly }) => (
          <Link
            key={to}
            to={to}
            className={`group relative flex min-h-[110px] flex-col items-center justify-center gap-2 overflow-hidden rounded-xl bg-gradient-to-br ${color} p-3 text-center text-white shadow-lg transition-all hover:-translate-y-0.5 hover:shadow-xl active:scale-[0.98]`}
          >
            <div className="rounded-full bg-white/20 p-2.5 backdrop-blur-sm transition-transform group-hover:scale-110">
              <Icon size={24} />
            </div>
            <span className="text-sm font-semibold tracking-wide">
              {label} {ownerOnly && <Lock size={12} className="inline -mt-0.5 ml-1 opacity-70" />}
            </span>
            {hint && (
              <span className="absolute right-2 top-2 rounded bg-white/20 px-1.5 py-0.5 text-[10px] font-medium backdrop-blur-sm">
                {hint}
              </span>
            )}
          </Link>
        ))}
      </div>

      {/* 5 Summary KPI Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 px-4 md:px-6 my-4">
        <MetricSummaryCard
          label="Today's Sales"
          value={`₹${summary?.today_sales.toFixed(2) || '0.00'}`}
          color="text-emerald-600 bg-emerald-50 border-emerald-100"
          icon={<IndianRupee size={18} />}
        />
        <MetricSummaryCard
          label="Month Sales"
          value={`₹${summary?.month_sales.toFixed(2) || '0.00'}`}
          color="text-blue-600 bg-blue-50 border-blue-100"
          icon={<TrendingUp size={18} />}
        />
        <MetricSummaryCard
          label="Customer Dues"
          value={`₹${summary?.customer_dues.toFixed(2) || '0.00'}`}
          color="text-amber-600 bg-amber-50 border-amber-100"
          icon={<Users size={18} />}
        />
        <MetricSummaryCard
          label="Supplier Dues"
          value={`₹${summary?.supplier_dues.toFixed(2) || '0.00'}`}
          color="text-red-600 bg-red-50 border-red-100"
          icon={<Truck size={18} />}
        />
        <MetricSummaryCard
          label="Stock Valuation"
          value={`₹${summary?.stock_value.toFixed(2) || '0.00'}`}
          color="text-sky-600 bg-sky-50 border-sky-100"
          icon={<Package size={18} />}
        />
      </div>

      <div className="px-4 mt-5 md:px-6 mb-6">
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {/* Low Stock Alerts */}
          <Card className="p-4 md:p-5 flex flex-col h-full">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-bold tracking-tight text-slate-900">
                <AlertTriangle className="text-amber-500" size={20} />
                Low Stock Alerts
              </h2>
              {low.length > 0 && (
                <Link to="/stock" className="flex items-center text-xs font-semibold text-sky-600 hover:text-sky-700">
                  View all <ChevronRight size={14} />
                </Link>
              )}
            </div>

            {low.length === 0 ? (
              <div className="flex flex-1 flex-col items-center justify-center py-8 text-center">
                <div className="mb-2 rounded-full bg-emerald-50 p-2.5 text-emerald-600">
                  <PackagePlus size={20} />
                </div>
                <p className="text-sm font-medium text-slate-900">All caught up!</p>
                <p className="text-xs text-slate-500">Your inventory is looking good.</p>
              </div>
            ) : (
              <ul className="divide-y divide-slate-100 flex-1 overflow-y-auto">
                {low.map((p) => (
                  <li key={p.id} className="flex items-center justify-between py-3 first:pt-0 last:pb-0">
                    <div className="flex items-center gap-3">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-100 font-bold text-slate-600 text-sm">
                        {p.name.charAt(0)}
                      </div>
                      <div>
                        <span className="block text-sm font-medium text-slate-900 leading-tight">{p.name}</span>
                        <span className="block text-[11px] text-slate-500">Left: {p.stock_display}</span>
                      </div>
                    </div>
                    <Badge variant="danger" className="px-2 py-0.5 text-xs">
                      {p.stock_display}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {/* Top Dues */}
          <Card className="p-4 md:p-5 flex flex-col h-full">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-base font-bold tracking-tight text-slate-900">
                <Wallet className="text-violet-500" size={20} />
                Pending Dues (Top 5)
              </h2>
              {dues.length > 0 && (
                <Link to="/customers" className="flex items-center text-xs font-semibold text-sky-600 hover:text-sky-700">
                  View all <ChevronRight size={14} />
                </Link>
              )}
            </div>

            {dues.length === 0 ? (
              <div className="flex flex-1 flex-col items-center justify-center py-8 text-center">
                <div className="mb-2 rounded-full bg-emerald-50 p-2.5 text-emerald-600">
                  <Wallet size={20} />
                </div>
                <p className="text-sm font-medium text-slate-900">Zero dues!</p>
                <p className="text-xs text-slate-500">All your customers have paid.</p>
              </div>
            ) : (
              <ul className="divide-y divide-slate-100 flex-1 overflow-y-auto">
                {dues.map((c) => (
                  <li key={c.id} className="flex items-center justify-between py-3 first:pt-0 last:pb-0">
                    <div className="flex items-center gap-3">
                      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-violet-50 font-bold text-violet-600 text-sm">
                        {c.name.charAt(0)}
                      </div>
                      <div>
                        <span className="block text-sm font-medium text-slate-900 leading-tight">{c.name}</span>
                        <span className="block text-[11px] text-slate-500">{c.phone}</span>
                      </div>
                    </div>
                    <Badge variant="warning" className="px-2 py-0.5 text-xs font-mono">
                      ₹{parseFloat(c.current_due_balance).toFixed(2)}
                    </Badge>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}

function MetricSummaryCard({ label, value, color, icon }: { label: string; value: string; color: string; icon: any }) {
  return (
    <Card className="p-3.5 shadow-sm border border-slate-200/80">
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">{label}</span>
        <div className={`p-1.5 rounded-lg border ${color}`}>{icon}</div>
      </div>
      <p className="text-lg font-bold text-slate-900 tracking-tight">{value}</p>
    </Card>
  )
}
