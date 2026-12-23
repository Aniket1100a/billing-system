import { Plus, Search, Users, IndianRupee, X, FileText } from 'lucide-react'
import { PaymentModal } from '../components/ui'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Page, Customer } from '../api'
import { useNavigate } from 'react-router-dom'
import { ErrorBox, PageHeader, Input, Button, Card, Badge, Field } from '../components/ui'


export default function Customers() {
  const navigate = useNavigate()
  const [customers, setCustomers] = useState<Customer[]>([])
  const [search, setSearch] = useState('')
  const [filterType, setFilterType] = useState<'ALL' | 'DUES' | 'NO_DUES'>('ALL')
  const [showForm, setShowForm] = useState(false)
  const [error, setError] = useState('')

  const [paymentCustomer, setPaymentCustomer] = useState<Customer | null>(null)

  const load = useCallback(async () => {
    try {
      const p = await api<Page<Customer>>(`/billing/customers/?page_size=500`)
      setCustomers(Array.isArray(p) ? p : p.results || [])
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load customers.')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const filteredCustomers = customers.filter(c => {
    const due = parseFloat(c.current_due_balance || '0')
    if (filterType === 'DUES' && due <= 0) return false
    if (filterType === 'NO_DUES' && due > 0) return false
    if (search.trim()) {
      const lowerSearch = search.toLowerCase()
      return c.name.toLowerCase().includes(lowerSearch) || c.phone.includes(lowerSearch)
    }
    return true
  })

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Customers & Dues" subtitle="Manage your customers and receive payments">
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'Add Customer'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {showForm && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <NewCustomer onSaved={() => { setShowForm(false); load() }} onCancel={() => setShowForm(false)} />
          </div>
        )}

        {paymentCustomer && (
          <PaymentModal
            title="Receive Payment"
            entityName={paymentCustomer.name}
            maxAmount={parseFloat(paymentCustomer.current_due_balance)}
            busy={false}
            error={''}
            onCancel={() => setPaymentCustomer(null)}
            onConfirm={async (amount, mode) => {
              try {
                await api('/billing/payments/', {
                  method: 'POST',
                  body: { customer: paymentCustomer.id, amount, mode }
                })
                setPaymentCustomer(null)
                load()
              } catch (err) {
                // To display this error cleanly, we would typically pass busy/error state to PaymentModal.
                // For now, we will handle it with an alert or basic logging for brevity if it fails here.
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
                placeholder="Search customers by name or phone..."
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
                All Customers ({customers.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('DUES')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'DUES' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                With Dues ({customers.filter(c => parseFloat(c.current_due_balance || '0') > 0).length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('NO_DUES')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'NO_DUES' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                No Dues ({customers.filter(c => parseFloat(c.current_due_balance || '0') <= 0).length})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Customer Name</th>
                  <th className="px-4 py-2.5">Phone & Address</th>
                  <th className="px-4 py-2.5 text-right">Balance Due</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredCustomers.map((c) => (
                  <tr key={c.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-violet-50 text-violet-600 font-bold">
                          {c.name.charAt(0)}
                        </div>
                        <div>
                          <span className="block font-medium text-slate-900 leading-tight">{c.name}</span>
                          <span className="block text-[11px] text-slate-400">Added: {new Date(c.created_at).toLocaleDateString()}</span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="block text-sm font-medium text-slate-700">{c.phone}</span>
                      <span className="block text-[11px] text-slate-500 truncate max-w-[200px]" title={c.address}>{c.address || '-'}</span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Badge variant={parseFloat(c.current_due_balance) > 0 ? 'warning' : 'success'} className="font-semibold">
                        {parseFloat(c.current_due_balance) > 0 ? `₹${parseFloat(c.current_due_balance).toFixed(2)}` : 'No Dues'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <Button
                          variant="ghost" size="sm"
                          onClick={() => navigate(`/customers/${c.id}`)}
                          title="View Ledger"
                          className="h-8 w-8 p-0"
                        >
                          <FileText size={16} />
                        </Button>
                        <Button
                          variant="ghost" size="sm"
                          disabled={parseFloat(c.current_due_balance) <= 0}
                          onClick={() => setPaymentCustomer(c)}
                          title="Receive Payment"
                          className="h-8 px-2 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-50"
                        >
                          <IndianRupee size={16} className="mr-1" /> Pay
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filteredCustomers.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <Users size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No customers found.</p>
                        <p className="text-[11px] mt-1">Start by adding a new customer.</p>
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

function NewCustomer({ onSaved, onCancel }: { onSaved: () => void, onCancel: () => void }) {
  const [f, setF] = useState({ name: '', phone: '', address: '', gstin: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value })

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/billing/customers/', { method: 'POST', body: f })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the customer.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-5 border-violet-100 bg-violet-50/20">
      <div className="flex justify-between items-center mb-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Add New Customer</h2>
          <p className="text-xs text-slate-500 mt-0.5">Register a new customer for billing.</p>
        </div>
        <Button variant="ghost" size="sm" onClick={onCancel} className="h-8 w-8 p-0 text-slate-400 hover:bg-slate-200">
          <X size={18} />
        </Button>
      </div>

      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />

        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Customer Name">
            <Input value={f.name} onChange={set('name')} autoFocus required placeholder="John Doe" />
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
            {busy ? 'Saving...' : 'Save Customer'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
