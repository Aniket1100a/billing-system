import { ArrowLeft } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { Card, Button, Badge } from '../components/ui'

export default function PurchaseView() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [purchase, setPurchase] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    api(`/inventory/purchases/${id}/`)
      .then(setPurchase)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <div className="p-8 text-center text-slate-500 mt-10">Loading purchase details...</div>
  if (error || !purchase) return <div className="p-8 text-center text-red-500 mt-10">{error || 'Purchase not found.'}</div>

  return (
    <div className="animate-in fade-in duration-300 pb-8 px-4 md:px-6 pt-6">
      <div className="flex items-center gap-4 mb-6">
        <Button variant="secondary" size="sm" onClick={() => navigate(-1)} className="h-9 px-3">
          <ArrowLeft size={16} className="mr-2" /> Back
        </Button>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Purchase Receipt</h1>
      </div>

      <Card className="w-full max-w-4xl mx-auto flex flex-col shadow-sm bg-white">
        <div className="flex justify-between items-center p-5 border-b border-slate-100 bg-slate-50/50">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Purchase Details</h2>
            <p className="text-sm text-slate-500">{new Date(purchase.created_at).toLocaleString()}</p>
          </div>
        </div>

        <div className="flex-1 p-6 md:p-8 space-y-8">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Purchased From</p>
              <p className="font-semibold text-slate-900 text-lg">{purchase.supplier_name}</p>
              {purchase.supplier_bill_no && <p className="text-sm text-slate-600 mt-1">Supplier Bill No: {purchase.supplier_bill_no}</p>}
            </div>
            <div className="text-right">
              <Badge variant={parseFloat(purchase.due_amount) > 0 ? 'warning' : 'success'} className="mb-2 px-3 py-1 text-sm">
                {parseFloat(purchase.due_amount) > 0 ? 'DUE PENDING' : 'PAID IN FULL'}
              </Badge>
            </div>
          </div>

          <div className="border rounded-xl overflow-hidden shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-500 border-b">
                <tr>
                  <th className="px-5 py-3 font-semibold">Item</th>
                  <th className="px-5 py-3 font-semibold text-right">Qty</th>
                  <th className="px-5 py-3 font-semibold text-right">Rate</th>
                  <th className="px-5 py-3 font-semibold text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {purchase.items?.map((item: any) => (
                  <tr key={item.id} className="hover:bg-slate-50/50">
                    <td className="px-5 py-4">
                      <p className="font-medium text-slate-900">{item.product_name}</p>
                      <p className="text-xs text-slate-500 mt-0.5">{item.unit_type}</p>
                    </td>
                    <td className="px-5 py-4 text-right">{parseFloat(item.quantity).toFixed(2)}</td>
                    <td className="px-5 py-4 text-right">₹{parseFloat(item.buying_price).toFixed(2)}</td>
                    <td className="px-5 py-4 text-right font-bold text-slate-900">₹{parseFloat(item.line_total).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex justify-end">
            <div className="w-72 space-y-3 text-sm">
              <div className="flex justify-between font-bold text-xl text-slate-900 pt-2">
                <span>Grand Total:</span>
                <span>₹{parseFloat(purchase.total_amount).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-emerald-600 pt-3 border-t border-slate-100">
                <span>Amount Paid:</span>
                <span className="font-semibold">₹{parseFloat(purchase.paid_amount).toFixed(2)}</span>
              </div>
              <div className="flex justify-between font-bold text-amber-600 text-lg">
                <span>Balance Due:</span>
                <span>₹{parseFloat(purchase.due_amount).toFixed(2)}</span>
              </div>
            </div>
          </div>

          {purchase.note && (
            <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 text-sm mt-8">
              <span className="font-bold text-slate-700">Note:</span> <span className="text-slate-600 ml-1">{purchase.note}</span>
            </div>
          )}
        </div>
      </Card>
    </div>
  )
}
