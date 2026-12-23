import { Plus, Search, Truck, IndianRupee, X, FileText } from 'lucide-react'
import { PaymentModal } from '../components/ui'
import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Page, Supplier } from '../api'
import { ErrorBox, PageHeader, Input, Button, Card, Badge, Field } from '../components/ui'

export default function Suppliers() {
  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [search, setSearch] = useState('')
  const [filterType, setFilterType] = useState<'ALL' | 'DUES' | 'NO_DUES'>('ALL')
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState('')
  const [paymentSupplier, setPaymentSupplier] = useState<Supplier | null>(null)
  const navigate = useNavigate()

  const load = useCallback(async () => {
    try {
      const p = await api<Page<Supplier>>(`/inventory/suppliers/?page_size=500`)
      setSuppliers(Array.isArray(p) ? p : p.results || [])
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load suppliers.')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const filteredSuppliers = suppliers.filter(s => {
    const due = parseFloat(s.current_due_balance || '0')
    if (filterType === 'DUES' && due <= 0) return false
    if (filterType === 'NO_DUES' && due > 0) return false
    if (search.trim()) {
      const q = search.toLowerCase()
      return s.name.toLowerCase().includes(q) || s.phone.includes(q)
    }
    return true
  })

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Suppliers & Dues" subtitle="Manage your suppliers and make payments">
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'Add Supplier'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {showForm && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <NewSupplier onSaved={() => { setShowForm(false); load() }} onCancel={() => setShowForm(false)} />
          </div>
        )}

        {paymentSupplier && (
          <PaymentModal
            title="Pay Supplier"
            entityName={paymentSupplier.name}
            maxAmount={parseFloat(paymentSupplier.current_due_balance)}
            busy={false}
            error={''}
            onCancel={() => setPaymentSupplier(null)}
            onConfirm={async (amount, mode) => {
              try {
                await api('/inventory/supplier-payments/', {
                  method: 'POST',
                  body: { supplier: paymentSupplier.id, amount, mode }
                })
                setPaymentSupplier(null)
                load()
              } catch (err) {
                alert(err instanceof Error ? err.message : 'Could not process payment.')
              }
            }}
          />
        )}

        <Card className="overflow-hidden shadow-sm">
          <div className="border-b border-slate-100 bg-slate-50/50 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="relative max-w-md w-full">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <Input
                className="pl-9 shadow-sm border-slate-200 text-sm"
                placeholder="Search suppliers by name or phone..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>

            <div className="flex items-center gap-1.5 bg-slate-200/60 p-1 rounded-lg self-start sm:self-auto text-xs font-semibold">
              <button
                type="button"
                onClick={() => setFilterType('ALL')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'ALL' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                All Suppliers ({suppliers.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('DUES')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'DUES' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                With Dues ({suppliers.filter(s => parseFloat(s.current_due_balance || '0') > 0).length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('NO_DUES')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'NO_DUES' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                No Dues ({suppliers.filter(s => parseFloat(s.current_due_balance || '0') <= 0).length})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Supplier Name</th>
                  <th className="px-4 py-2.5">Phone & Address</th>
                  <th className="px-4 py-2.5 text-right">Amount Due</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredSuppliers.map((s) => (
                  <tr key={s.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2.5">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-orange-100 text-orange-600 font-semibold text-xs">
                          {s.name.charAt(0).toUpperCase()}
                        </div>
                        <div>
                          <p className="font-medium text-slate-800">{s.name}</p>
                          {s.gstin && <p className="text-[10px] text-slate-400">GST: {s.gstin}</p>}
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="block text-sm font-medium text-slate-700">{s.phone}</span>
                      <span className="block text-[11px] text-slate-500 truncate max-w-[200px]" title={s.address}>{s.address || '-'}</span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Badge variant={parseFloat(s.current_due_balance) > 0 ? 'warning' : 'success'} className="font-semibold">
                        {parseFloat(s.current_due_balance) > 0
                          ? `₹${parseFloat(s.current_due_balance).toFixed(2)}`
                          : 'No Dues'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <Button
                          variant="ghost" size="sm"
                          disabled={parseFloat(s.current_due_balance) <= 0}
                          onClick={() => setPaymentSupplier(s)}
                          title="Pay Supplier"
                          className="h-8 px-2 text-orange-600 hover:text-orange-700 hover:bg-orange-50"
                        >
                          <IndianRupee size={16} className="mr-1" /> Pay
                        </Button>
                        <Button
                          variant="ghost" size="sm"
                          onClick={() => navigate(`/suppliers/${s.id}`)}
                          title="View Ledger"
                          className="h-8 w-8 p-0"
                        >
                          <FileText size={16} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filteredSuppliers.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <Truck size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No suppliers found.</p>
                        <p className="text-[11px] mt-1">Start by adding a new supplier.</p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  )
}

function NewSupplier({ onSaved, onCancel }: { onSaved: () => void; onCancel: () => void }) {
  const [f, setF] = useState({ name: '', phone: '', address: '', gstin: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/inventory/suppliers/', { method: 'POST', body: f })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the supplier.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-5 border-orange-100 bg-orange-50/20">
      <div className="flex justify-between items-center mb-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Add New Supplier</h2>
          <p className="text-xs text-slate-500 mt-0.5">Register a new supplier for purchases.</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onCancel} className="h-8 w-8 p-0 text-slate-400 hover:bg-slate-200">
          <X size={18} />
        </Button>
      </div>

      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />

        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Supplier Name">
            <Input value={f.name} onChange={set('name')} autoFocus required placeholder="e.g. Ramesh Traders" />
          </Field>
          <Field label="Phone Number">
            <Input value={f.phone} onChange={set('phone')} required placeholder="10-digit number" />
          </Field>
          <Field label="Address">
            <Input value={f.address} onChange={set('address')} required placeholder="City or Area" />
          </Field>
          <Field label="GSTIN (Optional)">
            <Input value={f.gstin} onChange={set('gstin')} placeholder="e.g. 27AAAAA0000A1Z5" />
          </Field>
        </div>

        <div className="flex justify-end pt-2">
          <Button disabled={busy || !f.name || !f.phone || !f.address} className="w-full md:w-auto">
            {busy ? 'Saving...' : 'Save Supplier'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
