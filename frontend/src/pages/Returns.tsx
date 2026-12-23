import { Plus, Search, RefreshCcw, X, Trash2, FileText, Pencil } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Page, Product, Customer } from '../api'
import { ErrorBox, PageHeader, Input, Select, Button, Card, Badge, Field } from '../components/ui'
import { useNavigate, useLocation } from 'react-router-dom'

interface SalesReturn {
  id: number
  customer: number
  customer_name: string
  bill_number: string | null
  settlement_mode: string
  total_amount: string
  note: string
  created_at: string
  items?: {
    id: number
    product: number
    product_name: string
    condition: string
    unit_type: string
    quantity: string
    rate: string
  }[]
}

export default function Returns() {
  const navigate = useNavigate()
  const location = useLocation()
  const [returns, setReturns] = useState<SalesReturn[]>([])
  const [search, setSearch] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [editingReturn, setEditingReturn] = useState<SalesReturn | null>(null)
  const [editLoading, setEditLoading] = useState<number | null>(null)
  const [error, setError] = useState('')

  const [customers, setCustomers] = useState<Customer[]>([])
  const [products, setProducts] = useState<Product[]>([])

  const load = useCallback(async () => {
    try {
      const [r, cust, prod] = await Promise.all([
        api<Page<SalesReturn>>(`/billing/returns/?page_size=50`),
        api<Page<Customer>>(`/billing/customers/?page_size=500`),
        api<Page<Product>>(`/inventory/products/?page_size=1000`)
      ])

      if (search.trim()) {
        const lowerSearch = search.toLowerCase()
        setReturns(r.results.filter(ret =>
          ret.customer_name.toLowerCase().includes(lowerSearch) ||
          (ret.bill_number && ret.bill_number.toLowerCase().includes(lowerSearch))
        ))
      } else {
        setReturns(r.results)
      }
      setCustomers(Array.isArray(cust) ? cust : cust.results || [])
      setProducts(prod.results || [])
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load returns.')
    }
  }, [search])

  useEffect(() => {
    const t = setTimeout(load, 250)
    return () => clearTimeout(t)
  }, [load])

  async function editReturn(id: number) {
    setEditLoading(id)
    setError('')
    try {
      const salesReturn = await api<SalesReturn>(`/billing/returns/${id}/`)
      setEditingReturn(salesReturn)
      setShowForm(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the return.')
    } finally {
      setEditLoading(null)
    }
  }

  useEffect(() => {
    const editId = (location.state as { editId?: number } | null)?.editId
    if (editId) editReturn(editId)
  }, [location.state])

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Sales Returns" subtitle="Process returned goods and adjust dues">
        <Button size="sm" onClick={() => {
          setShowForm(!showForm)
          setEditingReturn(null)
        }}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'Process Return'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {showForm && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <NewReturn
              key={editingReturn?.id ?? 'new'}
              customers={customers}
              products={products}
              salesReturn={editingReturn ?? undefined}
              onSaved={() => { setShowForm(false); setEditingReturn(null); load() }}
              onCancel={() => { setShowForm(false); setEditingReturn(null) }}
            />
          </div>
        )}

        <Card className="overflow-hidden shadow-sm">
          <div className="border-b border-slate-100 bg-slate-50/50 p-3">
            <div className="relative max-w-md">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <Input
                className="pl-9 shadow-sm border-slate-200 text-sm"
                placeholder="Search returns by customer or bill no..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Date</th>
                  <th className="px-4 py-2.5">Customer & Bill Ref</th>
                  <th className="px-4 py-2.5">Settlement</th>
                  <th className="px-4 py-2.5 text-right">Amount</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {returns.map((r) => (
                  <tr key={r.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-amber-50 text-amber-600">
                          <RefreshCcw size={14} />
                        </div>
                        <div>
                          <span className="block font-medium text-slate-900 leading-tight">
                            {new Date(r.created_at).toLocaleDateString()}
                          </span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="block font-medium text-slate-700">{r.customer_name}</span>
                      <span className="block text-[11px] text-slate-400">{r.bill_number ? `Ref: ${r.bill_number}` : 'No Ref'}</span>
                    </td>
                    <td className="px-4 py-2.5">
                      <Badge variant="default" className="text-[10px]">{r.settlement_mode.replace('_', ' ')}</Badge>
                    </td>
                    <td className="px-4 py-2.5 text-right font-medium text-slate-900">
                      ₹{parseFloat(r.total_amount).toFixed(2)}
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <Button variant="ghost" size="sm" className="h-8 w-8 p-0" title="View Details" onClick={() => navigate(`/returns/${r.id}`)}>
                          <FileText size={16} />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-8 w-8 p-0 text-sky-600 hover:text-sky-700 hover:bg-sky-50"
                          title="Edit Return"
                          disabled={editLoading === r.id}
                          onClick={() => editReturn(r.id)}
                        >
                          <Pencil size={16} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {returns.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <RefreshCcw size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No returns processed yet.</p>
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

function NewReturn({ customers, products, salesReturn, onSaved, onCancel }: {
  customers: Customer[]
  products: Product[]
  salesReturn?: SalesReturn
  onSaved: () => void
  onCancel: () => void
}) {
  const [customer, setCustomer] = useState(() => salesReturn ? String(salesReturn.customer) : '')
  const [settlementMode, setSettlementMode] = useState(() => salesReturn?.settlement_mode ?? 'DUE_ADJUSTMENT')
  const [note, setNote] = useState(() => salesReturn?.note ?? '')

  const [items, setItems] = useState<{ id: number; product: string; condition: string; unit_type: string; quantity: string; rate: string }[]>(() =>
    salesReturn?.items?.length
      ? salesReturn.items.map(item => ({
          id: item.id,
          product: String(item.product),
          condition: item.condition,
          unit_type: item.unit_type,
          quantity: item.quantity,
          rate: item.rate
        }))
      : [{ id: Date.now(), product: '', condition: 'SELLABLE', unit_type: 'BASE', quantity: '', rate: '' }]
  )

  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const updateItem = (index: number, key: string, value: string) => {
    const newItems = [...items]
    newItems[index] = { ...newItems[index], [key]: value }

    // Automatically switch unit type to BASE if product changes and has no pack/sub-pack unit
    if (key === 'product') {
      const prod = products.find(p => p.id.toString() === value)
      if (prod && !prod.pack_unit && !prod.sub_pack_unit) {
        newItems[index].unit_type = 'BASE'
      }
    }
    setItems(newItems)
  }

  const addItem = () => {
    setItems([...items, { id: Date.now(), product: '', condition: 'SELLABLE', unit_type: 'BASE', quantity: '', rate: '' }])
  }

  const removeItem = (index: number) => {
    if (items.length > 1) {
      setItems(items.filter((_, i) => i !== index))
    }
  }

  const totalAmount = items.reduce((acc, item) => {
    const q = parseFloat(item.quantity) || 0
    const p = parseFloat(item.rate) || 0
    return acc + (q * p)
  }, 0)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!customer) return setError("Please select a customer.")
    if (items.some(i => !i.product || !i.quantity || !i.rate)) {
      return setError("Please complete all product lines (Product, Quantity, Return Rate).")
    }

    setBusy(true)
    setError('')

    const body = {
      customer: Number(customer),
      settlement_mode: settlementMode,
      note: note,
      items: items.map(i => ({
        product: Number(i.product),
        condition: i.condition,
        unit_type: i.unit_type,
        quantity: i.quantity,
        rate: i.rate
      }))
    }

    try {
      await api(salesReturn ? `/billing/returns/${salesReturn.id}/` : '/billing/returns/', {
        method: salesReturn ? 'PUT' : 'POST',
        body
      })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the return.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-5 border-amber-100 bg-amber-50/20">
      <div className="flex justify-between items-center mb-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">{salesReturn ? 'Edit Sales Return' : 'Process Sales Return'}</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {salesReturn ? 'Update this return bill and adjust stock and customer balance.' : 'Record items returned by a customer.'}
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={onCancel} className="h-8 w-8 p-0 text-slate-400 hover:bg-slate-200">
          <X size={18} />
        </Button>
      </div>

      <form onSubmit={submit} className="space-y-6">
        <ErrorBox message={error} />

        {/* Header Information */}
        <div className="grid gap-4 md:grid-cols-4">
          <Field label="Customer">
            <Select value={customer} onChange={(e) => setCustomer(e.target.value)} required>
              <option value="">Select Customer...</option>
              {customers.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
            </Select>
          </Field>
          <Field label="Settlement Mode">
            <Select value={settlementMode} onChange={(e) => setSettlementMode(e.target.value)}>
              <option value="DUE_ADJUSTMENT">Reduce Due Balance</option>
              <option value="CASH_REFUND">Cash Refund</option>
              <option value="UPI_REFUND">UPI Refund</option>
            </Select>
          </Field>
          <div className="md:col-span-2">
            <Field label="Note">
              <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Reason for return..." />
            </Field>
          </div>
        </div>

        {/* Items List */}
        <div className="rounded-xl bg-white p-4 border border-slate-200 shadow-sm">
          <div className="mb-3 flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-700">Returned Products</h3>
          </div>

          <div className="space-y-3">
            {items.map((item, index) => {
              const selectedProd = products.find(p => p.id.toString() === item.product)

              return (
                <div key={item.id} className="flex flex-wrap md:flex-nowrap gap-3 items-end p-3 rounded-lg border border-slate-100 bg-slate-50">
                  <div className="w-full md:w-3/12">
                    <Field label="Product">
                      <Select value={item.product} onChange={(e) => updateItem(index, 'product', e.target.value)} required>
                        <option value="">Choose product...</option>
                        {products.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
                      </Select>
                    </Field>
                  </div>

                  <div className="w-full md:w-2/12">
                    <Field label="Condition">
                      <Select value={item.condition} onChange={(e) => updateItem(index, 'condition', e.target.value)}>
                        <option value="SELLABLE">Sellable (Restock)</option>
                        <option value="DAMAGED">Damaged</option>
                      </Select>
                    </Field>
                  </div>

                  <div className="w-full md:w-2/12">
                    <Field label="Unit">
                      <Select value={item.unit_type} onChange={(e) => updateItem(index, 'unit_type', e.target.value)} disabled={!selectedProd?.pack_unit && !selectedProd?.sub_pack_unit}>
                        <option value="BASE">{selectedProd?.base_unit || 'Piece'}</option>
                        {selectedProd?.sub_pack_unit && <option value="SUB_PACK">{selectedProd.sub_pack_unit}</option>}
                        {selectedProd?.pack_unit && <option value="PACK">{selectedProd.pack_unit}</option>}
                      </Select>
                    </Field>
                  </div>

                  <div className="w-full md:w-2/12">
                    <Field label="Quantity">
                      <Input type="number" step="0.001" min="0.001" value={item.quantity} onChange={(e) => updateItem(index, 'quantity', e.target.value)} required />
                    </Field>
                  </div>

                  <div className="w-full md:w-2/12">
                    <Field label={`Refund Rate (₹)`}>
                      <Input type="number" step="0.01" min="0" value={item.rate} onChange={(e) => updateItem(index, 'rate', e.target.value)} required />
                    </Field>
                  </div>

                  <div className="w-full md:w-1/12 flex justify-end pb-1 md:pb-0">
                    <Button type="button" variant="ghost" className="text-red-500 hover:text-red-700 hover:bg-red-50" onClick={() => removeItem(index)} disabled={items.length === 1}>
                      <Trash2 size={18} />
                    </Button>
                  </div>
                </div>
              )
            })}
          </div>

          <Button type="button" variant="secondary" size="sm" className="mt-3" onClick={addItem}>
            <Plus size={16} /> Add Another Product
          </Button>
        </div>

        {/* Footer / Summary */}
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-slate-50 p-4 rounded-xl border border-slate-200">
          <div className="flex items-center gap-4 mb-4 md:mb-0">
            <div className="bg-white p-3 rounded-lg shadow-sm border border-slate-200">
              <p className="text-xs text-slate-500 uppercase font-bold tracking-wider mb-1">Total Refund</p>
              <p className="text-lg font-bold text-slate-900">₹{totalAmount.toFixed(2)}</p>
            </div>
          </div>

          <Button size="lg" disabled={busy || !customer || items.length === 0}>
            {busy ? 'Saving...' : salesReturn ? 'Save Changes' : 'Complete Return'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
