import { Navigate, Route, Routes } from 'react-router-dom'
import Settings from './pages/Settings'
import Returns from './pages/Returns'
import ReturnView from './pages/ReturnView'
import { useAuth } from './auth'
import type { Role } from './api'
import Layout from './components/Layout'

import Home from './pages/Home'
import Login from './pages/Login'
import Reports from './pages/Reports'
import Stock from './pages/Stock'
import Purchases from './pages/Purchases'
import Billing from './pages/Billing'
import BillView from './pages/BillView'
import Customers from './pages/Customers'
import CustomerLedgerView from './pages/CustomerLedgerView'
import Suppliers from './pages/Suppliers'
import SupplierLedgerView from './pages/SupplierLedgerView'
import PurchaseView from './pages/PurchaseView'
import type { ReactNode } from 'react'

function OwnerOnly({ role, children }: { role: Role; children: ReactNode }) {
  // Staff are sent home; the backend enforces the same rule on every API call.
  return role === 'OWNER' ? <>{children}</> : <Navigate to="/" replace />
}

export default function App() {
  const { user, loading } = useAuth()

  if (loading) return null
  if (!user) return <Login />

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="billing" element={<Billing />} />
        <Route path="billing/:id" element={<BillView />} />
        <Route path="stock" element={<Stock />} />
        <Route path="purchases" element={<Purchases />} />
        <Route path="purchases/:id" element={<PurchaseView />} />
        <Route path="customers" element={<Customers />} />
        <Route path="customers/:id" element={<CustomerLedgerView />} />
        <Route path="suppliers" element={<Suppliers />} />
        <Route path="suppliers/:id" element={<SupplierLedgerView />} />
        <Route path="returns" element={<Returns />} />
        <Route path="returns/:id" element={<ReturnView />} />
        <Route path="reports" element={<OwnerOnly role={user.role}><Reports /></OwnerOnly>} />
        <Route path="settings" element={<OwnerOnly role={user.role}><Settings /></OwnerOnly>} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
