import { Plus, Search, ReceiptText, Printer, MessageCircle, X, Trash2, FileText, Download } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import type { Page, Product, Customer } from '../api'
import { useNavigate } from 'react-router-dom'
import { ErrorBox, PageHeader, Input, Select, Button, Card, Badge, Field } from '../components/ui'
import { PrintBill } from '../components/PrintBill'

interface Bill {
  id: number
  bill_number: string
  customer_name: string
  customer_phone?: string
  grand_total: string
  paid_total: string
  due_total: string
  created_at: string
  public_token: string
  note: string
}

export default function Billing() {
  const navigate = useNavigate()
  const [bills, setBills] = useState<Bill[]>([])
  const [search, setSearch] = useState('')
  const [filterType, setFilterType] = useState<'ALL' | 'DUE' | 'PAID'>('ALL')
  const [showForm, setShowForm] = useState(false)
  const [printingBill, setPrintingBill] = useState<Bill | null>(null)
  const [error, setError] = useState('')

  const [customers, setCustomers] = useState<Customer[]>([])
  const [products, setProducts] = useState<Product[]>([])

  const load = useCallback(async () => {
    try {
      const [p, cust, prod] = await Promise.all([
        api<Page<Bill>>(`/billing/bills/?page_size=50`),
        api<Page<Customer>>(`/billing/customers/?page_size=500`),
        api<Page<Product>>(`/inventory/products/?page_size=1000`)
      ])

      setBills(p.results)
      setCustomers(Array.isArray(cust) ? cust : cust.results || [])
      setProducts(prod.results || [])
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load bills.')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const filteredBills = bills.filter(b => {
    const due = parseFloat(b.due_total || '0')
    if (filterType === 'DUE' && due <= 0) return false
    if (filterType === 'PAID' && due > 0) return false
    if (search.trim()) {
      const lowerSearch = search.toLowerCase()
      return (
        b.customer_name.toLowerCase().includes(lowerSearch) ||
        b.bill_number.toLowerCase().includes(lowerSearch)
      )
    }
    return true
  })

  return (
    <div className="animate-in fade-in duration-300 pb-8">
      <PageHeader title="Billing" subtitle="Create and manage customer bills">
        <Button size="sm" onClick={() => setShowForm(!showForm)}>
          <Plus size={16} className={showForm ? 'rotate-45 transition-transform' : 'transition-transform'} />
          {showForm ? 'Cancel' : 'New Bill (F2)'}
        </Button>
      </PageHeader>

      <div className="space-y-4 px-4 md:px-6">
        <ErrorBox message={error} />

        {showForm && (
          <div className="animate-in slide-in-from-top-4 fade-in duration-300">
            <NewBill
              customers={customers}
              products={products}
              onSaved={() => { setShowForm(false); load() }}
              onCancel={() => setShowForm(false)}
            />
          </div>
        )}

        <Card className="overflow-hidden shadow-sm">
          <div className="border-b border-slate-100 bg-slate-50/50 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="relative max-w-md w-full">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" size={16} />
              <Input
                className="pl-9 shadow-sm border-slate-200 text-sm"
                placeholder="Search bills by customer or bill no..."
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
                All Bills ({bills.length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('DUE')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'DUE' ? 'bg-amber-500 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                Pending Dues ({bills.filter(b => parseFloat(b.due_total || '0') > 0).length})
              </button>
              <button
                type="button"
                onClick={() => setFilterType('PAID')}
                className={`px-3 py-1.5 rounded-md transition-all ${filterType === 'PAID' ? 'bg-emerald-600 text-white shadow-sm' : 'text-slate-600 hover:text-slate-900'}`}
              >
                Fully Paid ({bills.filter(b => parseFloat(b.due_total || '0') <= 0).length})
              </button>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50/80 text-slate-500 border-b border-slate-200 uppercase tracking-wider text-[10px] font-semibold">
                <tr>
                  <th className="px-4 py-2.5">Date & Bill No</th>
                  <th className="px-4 py-2.5">Customer</th>
                  <th className="px-4 py-2.5 text-right">Grand Total</th>
                  <th className="px-4 py-2.5 text-right">Status</th>
                  <th className="px-4 py-2.5 text-center">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filteredBills.map((b) => (
                  <tr key={b.id} className="transition-colors hover:bg-slate-50/60">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-3">
                        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-blue-50 text-blue-600">
                          <ReceiptText size={14} />
                        </div>
                        <div>
                          <span className="block font-medium text-slate-900 leading-tight">
                            {new Date(b.created_at).toLocaleDateString()}
                          </span>
                          <span className="block text-[11px] text-slate-400">{b.bill_number}</span>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-2.5 font-medium text-slate-700">
                      {b.customer_name}
                    </td>
                    <td className="px-4 py-2.5 text-right font-medium text-slate-900">
                      ₹{parseFloat(b.grand_total).toFixed(2)}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Badge variant={parseFloat(b.due_total) > 0 ? 'warning' : 'success'} className="font-semibold">
                        {parseFloat(b.due_total) > 0 ? `Due: ₹${parseFloat(b.due_total).toFixed(2)}` : 'Paid'}
                      </Badge>
                    </td>
                    <td className="px-4 py-2.5 text-center">
                      <div className="flex items-center justify-center gap-2">
                        <Button variant="ghost" size="sm" className="h-8 w-8 p-0" title="View Details" onClick={() => navigate(`/billing/${b.id}`)}>
                          <FileText size={16} />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setPrintingBill(b)} title="Print A4" className="h-8 w-8 p-0">
                          <Printer size={16} />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => {
                          window.open(`/api/billing/public-bills/${b.public_token}/pdf/`, '_blank')
                        }} title="Download PDF" className="h-8 w-8 p-0">
                          <Download size={16} />
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => {
                          const pdfUrl = `${window.location.origin}/api/billing/public-bills/${b.public_token}/pdf/`
                          const text = `Hi ${b.customer_name},\nHere is your invoice ${b.bill_number}:\nPDF: ${pdfUrl}\nTotal: Rs ${parseFloat(b.grand_total).toFixed(2)}\nPaid: Rs ${parseFloat(b.paid_total || '0').toFixed(2)}\nDue: Rs ${parseFloat(b.due_total).toFixed(2)}\nThank you!`
                          const phone = (b.customer_phone || '').replace(/\D/g, '')
                          const normalizedPhone = phone ? (phone.length === 10 ? `91${phone}` : phone) : ''
                          window.open(normalizedPhone ? `https://wa.me/${normalizedPhone}?text=${encodeURIComponent(text)}` : `https://wa.me/?text=${encodeURIComponent(text)}`, '_blank')
                        }} title="Send via WhatsApp" className="h-8 w-8 p-0 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-50">
                          <MessageCircle size={16} />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {filteredBills.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-10 text-center">
                      <div className="flex flex-col items-center justify-center text-slate-400">
                        <ReceiptText size={24} className="mb-2 opacity-50" />
                        <p className="text-sm">No bills generated yet.</p>
                        <p className="text-[11px] mt-1">Press F2 or click New Bill to start.</p>
                      </div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      {printingBill && <PrintBill bill={printingBill} onClose={() => setPrintingBill(null)} />}
    </div>
  )
}

function NewBill({ customers, products, onSaved, onCancel }: {
  customers: Customer[]
  products: Product[]
  onSaved: () => void
  onCancel: () => void
}) {
  const [customer, setCustomer] = useState('')
  const [isGst, setIsGst] = useState(false)
  const [paid, setPaid] = useState('')
  const [paymentMode, setPaymentMode] = useState('CASH')
  const [note, setNote] = useState('')

  const [isAddingCustomer, setIsAddingCustomer] = useState(false)
  const [newCust, setNewCust] = useState({ name: '', phone: '', address: '', gstin: '' })
  const [custBusy, setCustBusy] = useState(false)

  const [items, setItems] = useState<{ id: number; product: string; unit_type: string; quantity: string; selling_rate: string; tax_rate: string }[]>([
    { id: Date.now(), product: '', unit_type: 'BASE', quantity: '', selling_rate: '', tax_rate: '0' }
  ])

  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleAddCustomer() {
    if (!newCust.name || !newCust.phone || !newCust.address) {
      return setError("Customer name, phone, and address are required.")
    }
    setCustBusy(true)
    setError('')
    try {
      // Create it using the unified API URL we built
      const c = await api<Customer>('/billing/customers/', { method: 'POST', body: newCust })

      // Temporarily append it to the current UI list to avoid an immediate reload
      customers.push(c)

      setCustomer(String(c.id))
      setIsAddingCustomer(false)
      setNewCust({ name: '', phone: '', address: '', gstin: '' })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add customer.')
    } finally {
      setCustBusy(false)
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
    setItems([...items, { id: Date.now(), product: '', unit_type: 'BASE', quantity: '', selling_rate: '', tax_rate: '0' }])
  }

  const removeItem = (index: number) => {
    if (items.length > 1) {
      setItems(items.filter((_, i) => i !== index))
    }
  }

  // Calculate totals
  const subtotal = items.reduce((acc, item) => {
    const q = parseFloat(item.quantity) || 0
    const p = parseFloat(item.selling_rate) || 0
    return acc + (q * p)
  }, 0)

  const taxTotal = isGst ? items.reduce((acc, item) => {
    const q = parseFloat(item.quantity) || 0
    const p = parseFloat(item.selling_rate) || 0
    const tax = parseFloat(item.tax_rate) || 0
    return acc + ((q * p) * (tax / 100))
  }, 0) : 0

  const grandTotal = subtotal + taxTotal
  const dueAmount = grandTotal - (parseFloat(paid) || 0)

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!customer) return setError("Please select a customer.")
    if (items.some(i => !i.product || !i.quantity || !i.selling_rate)) {
      return setError("Please complete all product lines (Product, Quantity, Rate).")
    }

    setBusy(true)
    setError('')

    const body = {
      customer: Number(customer),
      is_gst: isGst,
      paid_total: paid || '0',
      payment_mode: parseFloat(paid) > 0 ? paymentMode : undefined,
      note: note,
      items: items.map(i => ({
        product: Number(i.product),
        unit_type: i.unit_type,
        quantity: i.quantity,
        selling_rate: i.selling_rate,
        tax_rate: isGst ? (i.tax_rate || '0') : '0'
      }))
    }

    try {
      await api('/billing/bills/', { method: 'POST', body })
      onSaved()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save the bill.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-5 border-blue-100 bg-blue-50/20">
      <div className="flex justify-between items-center mb-5">
        <div>
          <h2 className="text-lg font-bold text-slate-900">Create New Bill</h2>
          <p className="text-xs text-slate-500 mt-0.5">Generate a bill for a customer.</p>
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={onCancel} className="h-8 w-8 p-0 text-slate-400 hover:bg-slate-200">
          <X size={18} />
        </Button>
      </div>

      <form onSubmit={submit} className="space-y-6">
        <ErrorBox message={error} />

        {/* Header Information */}
        <div className="grid gap-4 md:grid-cols-4">
          <div className="space-y-1 md:col-span-2">
            {!isAddingCustomer ? (
              <div className="flex gap-2 items-end">
                <div className="flex-1">
                  <Field label="Customer">
                    <Select value={customer} onChange={(e) => setCustomer(e.target.value)} required>
                      <option value="">Select Customer...</option>
                      {customers.map(c => <option key={c.id} value={c.id}>{c.name} {c.phone ? `(${c.phone})` : ''}</option>)}
                    </Select>
                  </Field>
                </div>
                <Button type="button" variant="secondary" onClick={() => setIsAddingCustomer(true)} className="px-3" title="Add New Customer">
                  <Plus size={16} />
                </Button>
              </div>
            ) : (
              <div className="flex gap-2 items-end">
                <div className="flex-1">
                  <Field label="Customer">
                    <div className="flex items-center gap-2 h-9 px-3 rounded-lg border border-slate-200 bg-slate-100 text-sm text-slate-500">
                      Adding New...
                    </div>
                  </Field>
                </div>
                <Button type="button" variant="ghost" onClick={() => setIsAddingCustomer(false)} className="px-3 text-slate-400 hover:text-slate-600" title="Cancel">
                  <X size={16} />
                </Button>
              </div>
            )}
          </div>

          <Field label="Bill Type">
            <Select value={isGst ? "true" : "false"} onChange={(e) => setIsGst(e.target.value === "true")}>
              <option value="false">Non-GST</option>
              <option value="true">GST</option>
            </Select>
          </Field>
          <Field label="Note">
            <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Optional note..." />
          </Field>
        </div>

        {isAddingCustomer && (
          <div className="animate-in fade-in slide-in-from-top-2 rounded-lg bg-slate-50 p-4 border border-slate-200 shadow-inner">
            <div className="flex justify-between items-center mb-3">
              <h3 className="text-sm font-bold text-slate-700">Quick Add New Customer</h3>
            </div>
            <div className="grid gap-3 md:grid-cols-4 mb-3">
              <Input placeholder="Customer Name" value={newCust.name} onChange={e => setNewCust({...newCust, name: e.target.value})} autoFocus />
              <Input placeholder="Phone (10 digits)" value={newCust.phone} onChange={e => setNewCust({...newCust, phone: e.target.value})} />
              <Input placeholder="City/Address" value={newCust.address} onChange={e => setNewCust({...newCust, address: e.target.value})} />
              <Input placeholder="GSTIN (Optional)" value={newCust.gstin} onChange={e => setNewCust({...newCust, gstin: e.target.value})} />
            </div>
            <div className="flex justify-end">
              <Button type="button" size="sm" onClick={handleAddCustomer} disabled={custBusy || !newCust.name || !newCust.phone || !newCust.address}>
                {custBusy ? 'Saving...' : 'Save & Select Customer'}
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
                  <div className="w-full md:w-4/12">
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
                      <Input type="number" step="0.001" min="0.001" value={item.quantity} onChange={(e) => {
                        const val = parseFloat(e.target.value)
                        if (val < 0) updateItem(index, 'quantity', '0.001')
                        else updateItem(index, 'quantity', e.target.value)
                      }} required />
                    </Field>
                  </div>

                  <div className="w-full md:w-2/12">
                    <Field label={`Rate (₹)`}>
                      <Input type="number" step="0.01" min="0" value={item.selling_rate} onChange={(e) => {
                        const val = parseFloat(e.target.value)
                        if (val < 0) updateItem(index, 'selling_rate', '0')
                        else updateItem(index, 'selling_rate', e.target.value)
                      }} required />
                    </Field>
                  </div>

                  {isGst && (
                    <div className="w-full md:w-1/12">
                      <Field label={`Tax %`}>
                        <Input type="number" step="1" min="0" value={item.tax_rate} onChange={(e) => updateItem(index, 'tax_rate', e.target.value)} />
                      </Field>
                    </div>
                  )}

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
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 shadow-sm">
          <div className="flex flex-col lg:flex-row justify-between gap-6">

            {/* Left side: Totals summary */}
            <div className="flex flex-wrap gap-4">
              <div className="bg-white px-4 py-3 rounded-lg shadow-sm border border-slate-200 min-w-[120px]">
                <p className="text-[10px] text-slate-500 uppercase font-bold tracking-wider mb-1">Subtotal</p>
                <p className="text-base font-semibold text-slate-700">₹{subtotal.toFixed(2)}</p>
              </div>

              {isGst && taxTotal > 0 && (
                <div className="bg-white px-4 py-3 rounded-lg shadow-sm border border-slate-200 min-w-[120px]">
                  <p className="text-[10px] text-slate-500 uppercase font-bold tracking-wider mb-1">Tax</p>
                  <p className="text-base font-semibold text-slate-700">₹{taxTotal.toFixed(2)}</p>
                </div>
              )}

              <div className="bg-white px-4 py-3 rounded-lg shadow-sm border-blue-200 ring-1 ring-blue-100 min-w-[130px]">
                <p className="text-[10px] text-blue-500 uppercase font-bold tracking-wider mb-1">Grand Total</p>
                <p className="text-xl font-bold text-blue-900">₹{grandTotal.toFixed(2)}</p>
              </div>
            </div>

            {/* Right side: Payment & Action */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-4">

              <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 bg-white px-3 py-2.5 rounded-lg shadow-sm border border-slate-200">
                <div className="flex flex-col">
                  <span className="text-[10px] text-slate-500 uppercase font-bold tracking-wider mb-1">Amount Paid</span>
                  <div className="relative">
                    <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400 text-sm font-medium">₹</span>
                    <Input
                      type="number" step="0.01" min="0" max={grandTotal}
                      value={paid} onChange={(e) => {
                        const val = parseFloat(e.target.value)
                        if (val < 0) setPaid('0')
                        else setPaid(e.target.value)
                      }}
                      className="h-9 w-28 pl-7 pr-2 font-bold text-sm bg-slate-50" placeholder="0.00"
                    />
                  </div>
                </div>

                <div className="hidden sm:block w-px h-10 bg-slate-200 mx-1"></div>

                <div className="flex flex-col mt-2 sm:mt-0">
                  <span className="text-[10px] text-slate-500 uppercase font-bold tracking-wider mb-1">Mode</span>
                  <Select value={paymentMode} onChange={(e) => setPaymentMode(e.target.value)} className="h-9 py-0 px-2.5 text-xs font-semibold w-24 bg-slate-50">
                    <option value="CASH">Cash</option>
                    <option value="UPI">UPI</option>
                    <option value="BANK">Bank</option>
                  </Select>
                </div>
              </div>

              <div className="bg-white px-4 py-3 rounded-lg shadow-sm border border-slate-200 min-w-[130px]">
                <p className="text-[10px] text-slate-500 uppercase font-bold tracking-wider mb-1">Balance Due</p>
                <p className={`text-xl font-bold ${dueAmount > 0 ? 'text-amber-600' : 'text-emerald-600'}`}>
                  ₹{Math.max(0, dueAmount).toFixed(2)}
                </p>
              </div>

              <Button type="submit" size="lg" disabled={busy || !customer || items.length === 0} className="h-[68px] px-8 text-base">
                {busy ? 'Saving...' : 'Generate Bill'}
              </Button>
            </div>

          </div>
        </div>
      </form>
    </Card>
  )
}
