import { useEffect, useState } from 'react'
import { api } from '../api'

export function PrintLedger({ data, fromDate, toDate, onClose, partyType = 'customer' }: { data: any, fromDate: string, toDate: string, onClose: () => void, partyType?: 'customer' | 'supplier' }) {
  const [shop, setShop] = useState<{shop_name: string, address: string, gstin: string, phone: string} | null>(null)

  useEffect(() => {
    api<any>('/auth/settings/').then(setShop).catch(() => {})
  }, [])

  useEffect(() => {
    const t = setTimeout(() => {
      window.print()
      onClose()
    }, 500)
    return () => clearTimeout(t)
  }, [onClose])

  if (!data) return null

  // Calculate totals for print view
  const totalDebit = data.transactions.filter((t: any) => !t.is_credit).reduce((sum: number, t: any) => sum + t.amount, 0)
  const totalCredit = data.transactions.filter((t: any) => t.is_credit).reduce((sum: number, t: any) => sum + t.amount, 0)

  return (
    <div className="print-area fixed inset-0 z-[100] bg-white p-8 font-sans text-black" style={{ display: 'block', backgroundColor: 'white' }}>
      <div className="mx-auto max-w-4xl">
        <div className="flex justify-between items-start mb-8">
          <div>
            <h1 className="text-3xl font-bold">{shop?.shop_name || 'Shop Billing'}</h1>
            {shop?.address && <p className="text-sm text-gray-500 mt-1 whitespace-pre-wrap">{shop.address}</p>}
            {shop?.phone && <p className="text-sm text-gray-500 mt-1">Ph: {shop.phone}</p>}
            {shop?.gstin && <p className="text-sm text-gray-500 mt-1">GSTIN: {shop.gstin}</p>}
          </div>
          <div className="text-right">
            <h2 className="text-4xl font-bold text-gray-200">LEDGER</h2>
            <p className="font-bold mt-2">Statement of Account</p>
            <p className="text-sm text-gray-600">Generated: {new Date().toLocaleDateString()}</p>
          </div>
        </div>

        <div className="flex justify-between mb-8 p-4 border rounded-lg bg-gray-50">
          <div>
            <h3 className="font-bold text-gray-700 text-xs uppercase tracking-wider mb-2">{partyType === 'supplier' ? 'Supplier Details' : 'Customer Details'}</h3>
            <p className="font-bold text-lg">{data.customer.name}</p>
            {data.customer.phone && <p className="text-sm">Phone: {data.customer.phone}</p>}
            {data.customer.address && <p className="text-sm">Address: {data.customer.address}</p>}
          </div>
          <div className="text-right">
            <h3 className="font-bold text-gray-700 text-xs uppercase tracking-wider mb-2">Statement Period</h3>
            <p className="text-sm">{fromDate ? new Date(fromDate).toLocaleDateString() : 'Beginning'} - {toDate ? new Date(toDate).toLocaleDateString() : 'Present'}</p>
            <h3 className="font-bold text-gray-700 text-xs uppercase tracking-wider mt-4 mb-1">Current Balance</h3>
            <p className="font-bold text-xl">{parseFloat(data.customer.current_due_balance) > 0 ? `₹${parseFloat(data.customer.current_due_balance).toFixed(2)} DUE` : '₹0.00'}</p>
          </div>
        </div>

        <table className="w-full text-left border-collapse mb-8 text-sm">
          <thead>
            <tr className="border-b-2 border-black">
              <th className="py-2 font-bold">Date</th>
              <th className="py-2 font-bold">Particulars</th>
              <th className="py-2 font-bold text-right">Debit (₹)</th>
              <th className="py-2 font-bold text-right">Credit (₹)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {data.transactions?.map((tx: any) => (
              <tr key={tx.id}>
                <td className="py-3 whitespace-nowrap">{new Date(tx.date).toLocaleDateString()}</td>
                <td className="py-3">
                  <span className="font-medium">
                    {partyType === 'supplier'
                      ? (tx.type === 'PURCHASE' ? 'Purchase' : 'Payment Made')
                      : (tx.type === 'BILL' ? 'Invoice/Sales' : 'Payment Received')}
                  </span>
                  <span className="text-gray-500 ml-2">({tx.reference})</span>
                </td>
                <td className="py-3 text-right">{!tx.is_credit ? parseFloat(tx.amount).toFixed(2) : '-'}</td>
                <td className="py-3 text-right">{tx.is_credit ? parseFloat(tx.amount).toFixed(2) : '-'}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-black font-bold">
              <td colSpan={2} className="py-3 text-right">Period Totals:</td>
              <td className="py-3 text-right">₹{totalDebit.toFixed(2)}</td>
              <td className="py-3 text-right">₹{totalCredit.toFixed(2)}</td>
            </tr>
          </tfoot>
        </table>

        <div className="text-center text-sm text-gray-500 mt-16 pt-8 border-t">
          <p>This is a computer-generated statement and requires no signature.</p>
        </div>
      </div>
    </div>
  )
}
