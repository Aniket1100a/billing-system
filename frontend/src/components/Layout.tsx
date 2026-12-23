import {
  BarChart3, Home, LogOut, Package, ReceiptText, Settings, Truck, Users, RefreshCcw,
  ChevronLeft, ChevronRight, Store, Building2, Cloud, CloudOff, AlertTriangle
} from 'lucide-react'
import type { ComponentType } from 'react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'

interface NavItem {
  to: string
  label: string
  icon: ComponentType<{ size?: number; className?: string }>
  ownerOnly?: boolean
}

const NAV: NavItem[] = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/billing', label: 'Billing', icon: ReceiptText },
  { to: '/stock', label: 'Stock & Products', icon: Package },
  { to: '/purchases', label: 'Purchases', icon: Truck },
  { to: '/customers', label: 'Customers', icon: Users },
  { to: '/suppliers', label: 'Suppliers', icon: Building2 },
  { to: '\/returns', label: 'Returns', icon: RefreshCcw },
  { to: '/reports', label: 'Reports', icon: BarChart3, ownerOnly: true },
  { to: '/settings', label: 'Settings', icon: Settings, ownerOnly: true },
]

interface SyncStatus {
  cloud_configured: boolean
  pending: number | null
  failed: number | null
  conflicts: number | null
  last_pushed_at: string | null
  last_pulled_at: string | null
  last_error: string
  database_available?: boolean
}

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(false)
  const [syncStatus, setSyncStatus] = useState<SyncStatus | null>(null)

  // F2 = New Bill, from anywhere.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'F2') {
        e.preventDefault()
        navigate('/billing')
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [navigate])

  useEffect(() => {
    let stopped = false
    const refresh = async () => {
      try {
        const response = await fetch('/api/sync/status/', { cache: 'no-store' })
        if (!response.ok) throw new Error(`Sync status returned ${response.status}`)
        const status = await response.json() as SyncStatus
        if (!stopped) setSyncStatus(status)
      } catch {
        if (!stopped) setSyncStatus(null)
      }
    }
    refresh()
    const timer = window.setInterval(refresh, 30000)
    return () => { stopped = true; window.clearInterval(timer) }
  }, [])

  const items = NAV.filter((i) => !i.ownerOnly || user?.role === 'OWNER')

  const syncLabel = !syncStatus
    ? 'Sync unavailable'
    : syncStatus.database_available === false
      ? 'Cloud unavailable'
      : !syncStatus.cloud_configured
        ? 'Cloud not configured'
        : (syncStatus.pending || 0) > 0
          ? `${syncStatus.pending} pending`
          : (syncStatus.conflicts || 0) > 0
            ? 'Conflict needs review'
            : 'Cloud synced'
  const SyncIcon = syncStatus?.database_available === false || !syncStatus?.cloud_configured
    ? CloudOff
    : (syncStatus.pending || 0) > 0 || (syncStatus.conflicts || 0) > 0
      ? AlertTriangle
      : Cloud

  return (
    <div className="flex h-screen w-full bg-slate-50 overflow-hidden font-sans">
      {/* Desktop sidebar */}
      <aside
        className={`hidden md:flex flex-col bg-slate-950 text-slate-300 transition-all duration-300 ease-in-out relative z-20 shadow-2xl ${
          collapsed ? 'w-16' : 'w-60'
        }`}
      >
        <div className="flex h-14 items-center justify-between px-4">
          {!collapsed ? (
            <div className="flex items-center gap-2.5 text-white overflow-hidden whitespace-nowrap">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-sky-600 shadow-lg shadow-sky-600/20">
                <Store size={18} />
              </div>
              <span className="text-lg font-bold tracking-tight">Shop Billing</span>
            </div>
          ) : (
            <div className="flex h-8 w-8 mx-auto items-center justify-center rounded-lg bg-sky-600 shadow-lg shadow-sky-600/20 text-white">
              <Store size={18} />
            </div>
          )}
        </div>

        <button
          onClick={() => setCollapsed(!collapsed)}
          className="absolute -right-3 top-5 flex h-6 w-6 items-center justify-center rounded-full bg-slate-800 text-slate-400 shadow-md ring-2 ring-slate-950 hover:bg-sky-600 hover:text-white transition-colors"
          aria-label="Toggle menu"
        >
          {collapsed ? <ChevronRight size={14} /> : <ChevronLeft size={14} />}
        </button>

        <div className="mt-4 px-3 mb-2">
          <p className={`text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-2 px-2 ${collapsed ? 'text-center' : ''}`}>
            {collapsed ? '•••' : 'Main Menu'}
          </p>
        </div>

        <nav className="flex-1 space-y-1 px-3 overflow-y-auto no-scrollbar pb-4">
          {items.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              title={label}
              className={({ isActive }) =>
                `group flex items-center gap-3 rounded-lg px-3 py-2.5 transition-all duration-200 ${
                  isActive
                    ? 'bg-sky-600/10 text-sky-400 font-medium'
                    : 'hover:bg-slate-800/50 hover:text-white text-slate-400'
                } ${collapsed ? 'justify-center' : ''}`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon size={18} className={`transition-transform duration-200 ${isActive ? 'scale-110' : 'group-hover:scale-110'}`} />
                  {!collapsed && <span className="text-sm truncate">{label}</span>}

                  {isActive && !collapsed && (
                    <div className="absolute left-0 h-6 w-1 rounded-r-full bg-sky-500" />
                  )}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-slate-800/80">
          <div className={`mb-2 flex items-center gap-2 rounded-lg bg-slate-900/60 px-3 py-2 text-xs ${collapsed ? 'justify-center px-0' : ''}`} title={syncStatus?.last_error || syncLabel}>
            <SyncIcon size={15} className={syncStatus?.pending ? 'text-amber-400' : syncStatus?.conflicts ? 'text-red-400' : 'text-emerald-400'} />
            {!collapsed && <span className="truncate text-slate-300">{syncLabel}</span>}
          </div>

          <button
            onClick={logout}
            className={`group flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-slate-400 transition-all hover:bg-slate-800/50 hover:text-red-400 ${collapsed ? 'justify-center' : ''}`}
            title="Log out"
          >
            <LogOut size={18} className="transition-transform group-hover:-translate-x-1" />
            {!collapsed && (
              <div className="flex flex-col items-start truncate">
                <span className="text-sm font-medium">Log out</span>
                <span className="text-xs opacity-70 truncate w-full">{user?.username}</span>
              </div>
            )}
          </button>
        </div>
      </aside>

      <main className="flex-1 overflow-y-auto bg-slate-50/50 pb-20 md:pb-0 scroll-smooth relative">
        {/* Subtle top gradient for depth */}
        <div className="pointer-events-none absolute top-0 left-0 right-0 h-24 bg-gradient-to-b from-slate-200/40 to-transparent" />
        <div className="relative z-10 mx-auto max-w-7xl">
          <Outlet />
        </div>
      </main>

      {/* Mobile bottom bar */}
      <nav className="fixed inset-x-0 bottom-0 z-50 flex h-16 items-center justify-around border-t border-slate-200 bg-white/80 backdrop-blur-xl md:hidden px-2 pb-safe shadow-[0_-4px_15px_rgba(0,0,0,0.03)]">
        {items.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className="flex h-full flex-1 flex-col items-center justify-center gap-1 transition-colors text-slate-500 hover:text-slate-900"
          >
            <>
              <div className="flex items-center justify-center rounded-lg p-1 transition-all">
                <Icon size={20} />
              </div>
              <span className="text-[10px] tracking-wide">{label.split(' ')[0]}</span>
            </>
          </NavLink>
        ))}
        <button
          onClick={logout}
          className="flex h-full flex-1 flex-col items-center justify-center gap-1 text-slate-500 transition-colors hover:text-red-500"
        >
          <div className="flex items-center justify-center rounded-lg p-1">
            <LogOut size={20} />
          </div>
          <span className="text-[10px] tracking-wide">Logout</span>
        </button>
      </nav>
    </div>
  )
}
