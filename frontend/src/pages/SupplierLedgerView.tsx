import { ArrowLeft, FileText, ArrowDownRight, ArrowUpRight, Printer, Filter } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { api } from '../api'
import type { Supplier } from '../api'
import { Badge, Button, Card, Field, Input } from '../components/ui'
import { PrintLedger } from '../components/PrintLedger'

interface Transaction {
  id: string
  date: string
  type: 'PURCHASE' | 'PAYMENT'
  reference: string
  amount: number
  paid?: number
  due?: number
  is_credit: boolean
  note: string
  purchase_ref?: string
}

interface LedgerData {
  supplier: Supplier
  transactions: Transaction[]
}

export default function SupplierLedgerView() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState<LedgerData | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [printing, setPrinting] = useState(false)
  const [fromDate, setFromDate] = useState('')
  const [toDate, setToDate] = useState('')

  useEffect(() => {
    api<LedgerData>(`/inventory/suppliers/${id}/ledger/`)
      .then(setData)
      .catch(err => setError(err instanceof Error ? err.message : 'Could not load supplier ledger.'))
      .finally(() => setLoading(false))
  }, [id])

  const filteredTransactions = useMemo(() => {
    if (!data) return []
    return data.transactions.filter(tx => {
      const txDate = new Date(tx.date).getTime()
      if (fromDate && txDate < new Date(fromDate).getTime()) return false
      if (toDate && txDate > new Date(toDate).setHours(23, 59, 59, 999)) return false
      return true
    })
  }, [data, fromDate, toDate])

  const totals = useMemo(() => filteredTransactions.reduce((acc, tx) => {
    if (tx.is_credit) acc.credit += tx.amount
    else acc.debit += tx.amount
    return acc
  }, { debit: 0, credit: 0 }), [filteredTransactions])

  if (loading) return <div className="p-8 text-center text-slate-500 mt-10">Loading supplier ledger...</div>
  if (error || !data) return <div className="p-8 text-center text-red-500 mt-10">{error || 'Ledger not found.'}</div>

  const filteredData = { ...data, transactions: filteredTransactions }

  return (
    <div className="animate-in fade-in duration-300 pb-8 px-4 md:px-6 pt-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
        <div className="flex items-center gap-4">
          <Button variant="secondary" size="sm" onClick={() => navigate(-1)} className="h-9 px-3">
            <ArrowLeft size={16} className="mr-2" /> Back
          </Button>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Supplier Ledger</h1>
        </div>
        <Button onClick={() => setPrinting(true)} variant="secondary" className="shadow-sm">
          <Printer size={16} className="mr-2" /> Print / Export
        </Button>
      </div>

      <Card className="w-full max-w-5xl mx-auto flex flex-col shadow-sm bg-white overflow-hidden">
        <div className="flex flex-col md:flex-row justify-between items-start p-6 border-b border-slate-100 bg-slate-900 text-white">
          <div className="mb-6 md:mb-0">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-white/10 text-white font-bold text-2xl border border-white/20">
                {data.supplier.name.charAt(0).toUpperCase() || 'S'}
              </div>
              <div>
                <h2 className="text-2xl font-bold text-white tracking-tight">{data.supplier.name}</h2>
                <div className="flex gap-4 mt-1 text-slate-300 text-sm">
                  <span>{data.supplier.phone}</span>
                  {data.supplier.address && (
                    <><span className="opacity-40">•</span><span className="truncate max-w-[200px]" title={data.supplier.address}>{data.supplier.address}</span></>
                  )}
                </div>
              </div>
            </div>
          </div>
          <div className="w-full md:w-auto bg-white/5 rounded-xl p-4 border border-white/10 flex items-center justify-between md:justify-end gap-6">
            <div className="text-left md:text-right">
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-400 mb-1">Overall Balance</p>
              <p className={`text-2xl font-bold ${parseFloat(data.supplier.current_due_balance) > 0 ? 'text-amber-400' : 'text-emerald-400'}`}>
                {parseFloat(data.supplier.current_due_balance) > 0
                  ? `₹${parseFloat(data.supplier.current_due_balance).toFixed(2)} DUE`
                  : 'NO DUES'}
              </p>
            </div>
          </div>
        </div>

        <div className="p-4 border-b border-slate-100 bg-slate-50/50 flex flex-col sm:flex-row items-end gap-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-700 pb-2"><Filter size={16} /> Filters:</div>
          <div className="flex-1 grid grid-cols-2 md:grid-cols-4 gap-4 w-full">
            <Field label="From Date"><Input type="date" value={fromDate} onChange={e => setFromDate(e.target.value)} className="h-9" /></Field>
            <Field label="To Date"><Input type="date" value={toDate} onChange={e => setToDate(e.target.value)} className="h-9" /></Field>
          </div>
          <Button variant="ghost" className="h-9 px-4 w-full sm:w-auto" onClick={() => { setFromDate(''); setToDate('') }} disabled={!fromDate && !toDate}>Clear</Button>
        </div>

        <div className="flex-1 bg-white">
          {filteredTransactions.length === 0 ? (
            <div className="flex flex-col items-center justify-center h-64 text-slate-400">
              <FileText size={32} className="mb-3 opacity-50" />
              <p className="font-medium text-slate-600">No transactions found.</p>
              <p className="text-sm mt-1">Try adjusting your date filters.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 border-b border-slate-200 uppercase tracking-wider text-[10px] font-bold text-slate-500">
                  <tr>
                    <th className="px-6 py-4">Date & Time</th>
                    <th className="px-6 py-4">Particulars</th>
                    <th className="px-6 py-4 text-right">Debit (We paid)</th>
                    <th className="px-6 py-4 text-right">Credit (We bought)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredTransactions.map(tx => (
                    <tr key={tx.id} className="transition-colors hover:bg-slate-50/60">
                      <td className="px-6 py-4">
                        <span className="block font-semibold text-slate-900 leading-tight">{new Date(tx.date).toLocaleDateString()}</span>
                        <span className="block text-[11px] text-slate-400 mt-1">{new Date(tx.date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                      </td>
                      <td className="px-6 py-4">
                        <Badge className="bg-slate-100 text-slate-700 border-slate-200 shadow-sm">{tx.type === 'PURCHASE' ? 'PURCHASE' : 'PAYMENT'}</Badge>
                        <span className="block text-xs font-medium text-slate-700 mt-1.5">
                          {tx.type === 'PURCHASE' ? (
                            <>Purchase: {tx.reference}{tx.paid !== undefined && tx.due !== undefined && <div className="text-[10px] text-slate-400 mt-1">Total: ₹{tx.amount.toFixed(2)} | Paid: ₹{tx.paid.toFixed(2)} | Due: ₹{tx.due.toFixed(2)}</div>}</>
                          ) : (
                            <>Mode: {tx.reference}{tx.purchase_ref && <div className="text-[10px] text-slate-400 mt-1">For Purchase: {tx.purchase_ref}</div>}</>
                          )}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-right font-medium">
                        {!tx.is_credit ? <div className="flex items-center justify-end gap-1.5 text-red-600 font-bold">₹{tx.amount.toFixed(2)} <ArrowUpRight size={14} /></div> : '-'}
                      </td>
                      <td className="px-6 py-4 text-right font-medium">
                        {tx.is_credit ? <div className="flex items-center justify-end gap-1.5 text-emerald-600 font-bold">₹{tx.amount.toFixed(2)} <ArrowDownRight size={14} /></div> : '-'}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot className="bg-slate-50 border-t-2 border-slate-200">
                  <tr>
                    <td colSpan={2} className="px-6 py-4 text-right font-bold text-slate-600 uppercase text-xs tracking-wider">Totals for selected period:</td>
                    <td className="px-6 py-4 text-right font-bold text-red-600 text-base">₹{totals.debit.toFixed(2)}</td>
                    <td className="px-6 py-4 text-right font-bold text-emerald-600 text-base">₹{totals.credit.toFixed(2)}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          )}
        </div>
      </Card>

      {printing && <PrintLedger data={{ customer: data.supplier, transactions: filteredData.transactions }} fromDate={fromDate} toDate={toDate} onClose={() => setPrinting(false)} partyType="supplier" />}
    </div>
  )
}
