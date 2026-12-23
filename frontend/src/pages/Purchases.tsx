import { Plus, Search, Truck, X, Trash2, FileText, IndianRupee, Pencil } from 'lucide-react'
import { PaymentModal } from '../components/ui'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Page, Product } from '../api'
import { useNavigate } from 'react-router-dom'
import { ErrorBox, PageHeader, Input, Select, Button, Card, Badge, Field } from '../components/ui'

interface Purchase {
  id: number
  supplier: number
  supplier_name: string
  supplier_bill_no: string
  purchase_date: string
  total_amount: string
  paid_amount: string
  due_amount: string
  status: string
  note: string
  created_at: string
  allocated_amount?: string
  items?: PurchaseLine[]
}

interface PurchaseLine {
  id: number
  product: number
  product_name: string
  unit_type: string
  quantity: string
  buying_price: string
}

interface Supplier {
  id: number
  name: string
  phone: string
  current_due_balance: string
}

export default function Purchases() {
  const navigate = useNavigate()
  const [purchases, setPurchases] = useState<Purchase[]>([])
  const [search, setSearch] = useState('')
  const [filterType, setFilterType] = useState<'ALL' | 'DUE' | 'PAID'>('ALL')
  const [showForm, setShowForm] = useState(false)
  const [editingPurchase, setEditingPurchase] = useState<Purchase | null>(null)
  const [editLoading, setEditLoading] = useState<number | null>(null)
  const [paymentSupplier, setPaymentSupplier] = useState<Purchase | null>(null)
  const [error, setError] = useState('')

  const [suppliers, setSuppliers] = useState<Supplier[]>([])
  const [products, setProducts] = useState<Product[]>([])

  const load = useCallback(async () => {
    try {
      const [p, sup, prod] = await Promise.all([
        api<Page<Purchase>>(`/inventory/purchases/?page_size=50`),
        api<Page<Supplier>>(`/inventory/suppliers/?page_size=500`),
        api<Page<Product>>(`/inventory/products/?page_size=1000`)
      ])

      setPurchases(p.results)
      // Depending on whether SupplierViewSet uses Pagination or not, Page<Supplier> may return .results or an array
      setSuppliers(Array.isArray(sup) ? sup : sup.results || [])
      setProducts(prod.results || [])
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load purchases.')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  async function editPurchase(id: number) {
    setEditLoading(id)
    setError('')
    try {
      const purchase = await api<Purchase>(`/inventory/purchases/${id}/`)
      setEditingPurchase(purchase)
      setShowForm(true)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the purchase.')
    } finally {
      setEditLoading(null)
    }
  }

  const filteredPurchases = purchases.filter(p => {
    const due = parseFloat(p.due_amount || '0')
    if (filterType === 'DUE' && due <= 0) return false
    if (filterType === 'PAID' && due > 0) return false
    if (search.trim()) {
      const lowerSearch = search.toLowerCase()
      return (
        p.supplier_name.toLowerCase().includes(lowerSearch) ||
        p.supplier_bill_no.toLowerCase().includes(lowerSearch)
      )
    }
    return true
  })

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Purchases" subtitle="Manage stock purchases from suppliers">
        <Button size="sm" onClick={() => {
          setShowForm(!showForm)
          setEditingPurchase(null)
        }}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'Add Purchase'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {showForm && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <NewPurchase
              key={editingPurchase?.id ?? 'new'}
              suppliers={suppliers}
              products={products}
              purchase={editingPurchase ?? undefined}
              onSaved={() => { setShowForm(false); setEditingPurchase(null); load() }}
              onCancel={() => { setShowForm(false); setEditingPurchase(null) }}
              onSupplierAdded={load}
            />
          </div>
        )}

        {paymentSupplier && (
          <PaymentModal
            title="Settle Supplier Due"
            entityName={paymentSupplier.supplier_name}
            maxAmount={parseFloat(paymentSupplier.due_amount)}
            busy={false}
            error={''}
            onCancel={() => setPaymentSupplier(null)}
            onConfirm={async (amount, mode) => {
              try {
                await api('/inventory/supplier-payments/', {
                  method: 'POST',
                  body: { supplier: paymentSupplier.supplier, amount, mode }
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
                placeholder="Search purchases by supplier or bill no..."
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
                All Purchases ({purchases.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('DUE')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'DUE' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                Pending Dues ({purchases.filter(p => parseFloat(p.due_amount || '0') > 0).length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('PAID')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'PAID' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                Fully Paid ({purchases.filter(p => parseFloat(p.due_amount || '0') <= 0).length})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Date & Bill No</th>
                  <th className="px-4 py-2.5">Supplier</th>
                  <th className="px-4 py-2.5 text-right">Total Amount</th>
                  <th className="px-4 py-2.5 text-right">Status</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredPurchases.map((p) => (
                  <tr key={p.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-emerald-50 text-emerald-600">
                          <Truck size={14} />
                        </div>
                        <div>
                          <span className="block font-medium text-slate-900 leading-tight">{p.purchase_date}</span>
                          <span className="block text-[11px] text-slate-400">Bill: {p.supplier_bill_no || '-'}</span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-slate-700">
                      {p.supplier_name}
                    </td>
                    <td className="px-4 py-2.5 text-right font-medium text-slate-900">
                      ₹{parseFloat(p.total_amount).toFixed(2)}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Badge variant={p.due_amount !== "0.00" ? 'warning' : 'success'} className="font-semibold">
                        {p.due_amount !== "0.00" ? `Due: ₹${parseFloat(p.due_amount).toFixed(2)}` : 'Paid'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <Button
                          variant="ghost" size="sm" className="h-8 w-8 p-0" title="View Details" onClick={() => navigate(`/purchases/${p.id}`)}
                        >
                          <FileText size={16} />
                        </Button>
                        <Button
                          variant="ghost" size="sm"
                          className="h-8 w-8 p-0 text-sky-600 hover:text-sky-700 hover:bg-sky-50"
                          title="Edit Purchase"
                          disabled={editLoading === p.id || p.status !== 'ACTIVE'}
                          onClick={() => editPurchase(p.id)}
                        >
                          <Pencil size={16} />
                        </Button>
                        <Button
                          variant="ghost" size="sm"
                          className="h-8 w-8 p-0 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-50"
                          disabled={parseFloat(p.due_amount) <= 0}
                          title="Clear Due"
                          onClick={() => setPaymentSupplier(p)}
                        >
                          <IndianRupee size={16} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filteredPurchases.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <Truck size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No purchases found.</p>
                        <p className="text-[11px] mt-1">Start by adding a new purchase.</p>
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

function NewPurchase({ suppliers, products, purchase, onSaved, onCancel, onSupplierAdded }: {
  suppliers: Supplier[]
  products: Product[]
  purchase?: Purchase
  onSaved: () => void
  onCancel: () => void
  onSupplierAdded: () => Promise<void> | void
}) {
  const [supplier, setSupplier] = useState(() => purchase ? String(purchase.supplier) : '')
  const [billNo, setBillNo] = useState(() => purchase?.supplier_bill_no ?? '')
  const [date, setDate] = useState(() => purchase?.purchase_date ?? new Date().toISOString().split('T')[0])
  const [paid, setPaid] = useState(() => purchase?.paid_amount ?? '')
  const [note, setNote] = useState(() => purchase?.note ?? '')

  const [isAddingSupplier, setIsAddingSupplier] = useState(false)
  const [newSup, setNewSup] = useState({ name: '', phone: '', address: '', gstin: '' })
  const [supBusy, setSupBusy] = useState(false)

  const [items, setItems] = useState<{ id: number; product: string; unit_type: string; quantity: string; buying_price: string }[]>(() =>
    purchase?.items?.length
      ? purchase.items.map(item => ({
          id: item.id,
          product: String(item.product),
          unit_type: item.unit_type,
          quantity: item.quantity,
          buying_price: item.buying_price
        }))
      : [{ id: Date.now(), product: '', unit_type: 'BASE', quantity: '', buying_price: '' }]
  )

  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleAddSupplier() {
    if (!newSup.name || !newSup.phone || !newSup.address) {
      return setError("Supplier name, phone, and address are required.")
    }
    setSupBusy(true)
    setError('')
    try {
      const s = await api<Supplier>('/inventory/suppliers/', { method: 'POST', body: newSup })
      await onSupplierAdded()
      setSupplier(String(s.id))
      setIsAddingSupplier(false)
      setNewSup({ name: '', phone: '', address: '', gstin: '' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add supplier.')
    } finally {
      setSupBusy(false)
    }
  }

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
    setItems([...items, { id: Date.now(), product: '', unit_type: 'BASE', quantity: '', buying_price: '' }])
  }

  const removeItem = (index: number) => {
    if (items.length > 1) {
      setItems(items.filter((_, i) => i !== index))
    }
  }

  // Calculate totals
  const totalAmount = items.reduce((acc, item) => {
    const q = parseFloat(item.quantity) || 0
    const p = parseFloat(item.buying_price) || 0
    return acc + (q * p)
  }, 0)

  const dueAmount = totalAmount - (parseFloat(paid) || 0)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!supplier) return setError("Please select a supplier.")
    if (items.some(i => !i.product || !i.quantity || !i.buying_price)) {
      return setError("Please complete all product lines (Product, Quantity, Price).")
    }

    setBusy(true)
    setError('')

    const body = {
      supplier: Number(supplier),
      supplier_bill_no: billNo,
      purchase_date: date,
      paid_amount: paid || '0',
      note: note,
      items: items.map(i => ({
        product: Number(i.product),
        unit_type: i.unit_type,
        quantity: i.quantity,
        buying_price: i.buying_price
      }))
    }

    try {
      await api(purchase ? `/inventory/purchases/${purchase.id}/` : '/inventory/purchases/', {
        method: purchase ? 'PUT' : 'POST',
        body
      })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the purchase.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-5 border-emerald-100 bg-emerald-50/20">
      <div className="flex justify-between items-center mb-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">{purchase ? 'Edit Purchase' : 'Add New Purchase'}</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            {purchase ? 'Update this bill and its stock entries.' : 'Record a new purchase to update your stock instantly.'}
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
          <div className="space-y-1">
            {!isAddingSupplier ? (
              <div className="flex gap-2 items-end">
                <div className="flex-1">
                  <Field label="Supplier">
                    <Select
                      value={supplier}
                      onChange={(e) => setSupplier(e.target.value)}
                      required
                      disabled={parseFloat(purchase?.allocated_amount || '0') > 0}
                    >
                      <option value="">Select Supplier...</option>
                      {suppliers.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </Select>
                  </Field>
                </div>
                <Button type="button" variant="secondary" onClick={() => setIsAddingSupplier(true)} className="px-3" title="Add New Supplier">
                  <Plus size={16} />
                </Button>
              </div>
            ) : (
              <div className="flex gap-2 items-end">
                <div className="flex-1">
                  <Field label="Supplier">
                    <div className="flex items-center gap-2 h-9 px-3 rounded-lg border border-slate-200 bg-slate-100 text-sm text-slate-500">
                      Adding New...
                    </div>
                  </Field>
                </div>
                <Button type="button" variant="ghost" onClick={() => setIsAddingSupplier(false)} className="px-3 text-slate-400 hover:text-slate-600" title="Cancel">
                  <X size={16} />
                </Button>
              </div>
            )}
          </div>

          <Field label="Bill Number">
            <Input value={billNo} onChange={(e) => setBillNo(e.target.value)} placeholder="e.g. INV-9923" />
          </Field>
          <Field label="Purchase Date">
            <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
          </Field>
          <Field label="Note">
            <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Optional note..." />
          </Field>
        </div>

        {isAddingSupplier && (
          <div className="animate-in fade-in slide-in-from-top-2 rounded-lg bg-slate-50 p-4 border border-slate-200 shadow-inner">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-sm font-bold text-slate-700">Quick Add New Supplier</h3>
            </div>
            <div className="grid gap-3 md:grid-cols-4 mb-3">
              <Input placeholder="Supplier Name" value={newSup.name} onChange={e => setNewSup({...newSup, name: e.target.value})} autoFocus />
              <Input placeholder="Phone (10 digits)" value={newSup.phone} onChange={e => setNewSup({...newSup, phone: e.target.value})} />
              <Input placeholder="City/Address" value={newSup.address} onChange={e => setNewSup({...newSup, address: e.target.value})} />
              <Input placeholder="GSTIN (Optional)" value={newSup.gstin} onChange={e => setNewSup({...newSup, gstin: e.target.value})} />
            </div>
            <div className="flex justify-end">
              <Button type="button" size="sm" onClick={handleAddSupplier} disabled={supBusy || !newSup.name || !newSup.phone || !newSup.address}>
                {supBusy ? 'Saving...' : 'Save & Select Supplier'}
              </Button>
            </div>
          </div>
        )}

        {/* Items List */}
        <div className="rounded-xl bg-white p-4 border border-slate-200 shadow-sm">
          <div className="mb-3 flex justify-between items-center">
            <h3 className="text-sm font-bold text-slate-700">Products</h3>
          </div>

          <div className="space-y-3">
            {items.map((item, index) => {
              const selectedProd = products.find(p => p.id.toString() === item.product)

              return (
                <div key={item.id} className="flex flex-wrap md:flex-nowrap gap-3 items-end p-3 rounded-lg border border-slate-100 bg-slate-50">
                  <div className="w-full md:w-5/12">
                    <Field label="Product">
                      <Select value={item.product} onChange={(e) => updateItem(index, 'product', e.target.value)} required>
                        <option value="">Choose product...</option>
                        {products.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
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
                    <Field label={`Price / Unit (₹)`}>
                      <Input type="number" step="0.01" min="0" value={item.buying_price} onChange={(e) => updateItem(index, 'buying_price', e.target.value)} required />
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
          <div className="flex flex-col md:flex-row gap-4 mb-4 md:mb-0">
            <div className="bg-white p-3 rounded-lg shadow-sm border border-slate-200">
              <p className="text-xs text-slate-500 uppercase font-bold tracking-wider mb-1">Total Amount</p>
              <p className="text-lg font-bold text-slate-900">₹{totalAmount.toFixed(2)}</p>
            </div>

            <div className="bg-white p-3 rounded-lg shadow-sm border border-slate-200 flex items-center gap-3">
              <div>
                <p className="text-xs text-slate-500 uppercase font-bold tracking-wider mb-1">Amount Paid</p>
                <Input
                  type="number" step="0.01" min={purchase?.allocated_amount || '0'} max={totalAmount}
                  value={paid} onChange={(e) => {
                    const val = parseFloat(e.target.value)
                    if (val < 0) setPaid('0')
                    else setPaid(e.target.value)
                  }}
                  className="h-8 w-32 font-bold" placeholder="0.00"
                />
              </div>
            </div>

            <div className="bg-white p-3 rounded-lg shadow-sm border border-slate-200">
              <p className="text-xs text-slate-500 uppercase font-bold tracking-wider mb-1">Balance Due</p>
              <p className={`text-lg font-bold ${dueAmount > 0 ? 'text-amber-600' : 'text-emerald-600'}`}>
                ₹{Math.max(0, dueAmount).toFixed(2)}
              </p>
            </div>
          </div>

          <Button size="lg" disabled={busy || !supplier || items.length === 0}>
            {busy ? 'Saving...' : purchase ? 'Save Changes' : 'Complete Purchase'}
          </Button>
        </div>
      </form>
    </Card>
  )
}
