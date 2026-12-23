import { useEffect, useState } from 'react'
import { api } from '../api'

export function PrintBill({ bill, onClose }: { bill: any, onClose: () => void }) {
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

  if (!bill) return null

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
            <h2 className="text-4xl font-bold text-gray-200">INVOICE</h2>
            <p className="font-bold mt-2">{bill.bill_number}</p>
            <p className="text-sm text-gray-600">Date: {new Date(bill.created_at).toLocaleDateString()}</p>
          </div>
        </div>

        <div className="mb-8 p-4 border rounded-lg bg-gray-50">
          <h3 className="font-bold text-gray-700 text-xs uppercase tracking-wider mb-2">Bill To</h3>
          <p className="font-bold text-lg">{bill.customer_name}</p>
          {bill.customer_phone && <p className="text-sm">Phone: {bill.customer_phone}</p>}
        </div>

        <table className="w-full text-left border-collapse mb-8">
          <thead>
            <tr className="border-b-2 border-black">
              <th className="py-2 text-sm font-bold">#</th>
              <th className="py-2 text-sm font-bold">Item Description</th>
              <th className="py-2 text-sm font-bold text-right">Qty</th>
              <th className="py-2 text-sm font-bold text-right">Rate</th>
              {bill.is_gst && <th className="py-2 text-sm font-bold text-right">Tax %</th>}
              {bill.is_gst && <th className="py-2 text-sm font-bold text-right">Tax Amt</th>}
              <th className="py-2 text-sm font-bold text-right">Total</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {bill.items?.map((item: any, i: number) => (
              <tr key={item.id}>
                <td className="py-3 text-sm">{i + 1}</td>
                <td className="py-3 text-sm font-medium">
                  {item.product_name}
                  <span className="text-xs text-gray-500 ml-2">({item.unit_type})</span>
                </td>
                <td className="py-3 text-sm text-right">{parseFloat(item.quantity).toFixed(2)}</td>
                <td className="py-3 text-sm text-right">₹{parseFloat(item.selling_rate).toFixed(2)}</td>
                {bill.is_gst && <td className="py-3 text-sm text-right">{parseFloat(item.tax_rate).toFixed(1)}%</td>}
                {bill.is_gst && <td className="py-3 text-sm text-right">₹{parseFloat(item.tax_amount).toFixed(2)}</td>}
                <td className="py-3 text-sm text-right font-bold">₹{parseFloat(item.line_total).toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="flex justify-between items-end mb-8">
          <div className="pb-1">
            {bill.customer_total_due !== undefined && parseFloat(bill.customer_total_due) > 0 && (
              <p className="text-sm font-bold text-black">
                Pending Balance: ₹{parseFloat(bill.customer_total_due).toFixed(2)}
              </p>
            )}
          </div>

          <div className="w-64 space-y-2">
            <div className="flex justify-between text-sm">
              <span>Subtotal:</span>
              <span>₹{parseFloat(bill.subtotal).toFixed(2)}</span>
            </div>
            {bill.is_gst && parseFloat(bill.tax_total) > 0 && (
              <div className="flex justify-between text-sm">
                <span>Total Tax:</span>
                <span>₹{parseFloat(bill.tax_total).toFixed(2)}</span>
              </div>
            )}
            <div className="flex justify-between font-bold text-lg pt-2 border-t border-black">
              <span>Grand Total:</span>
              <span>₹{parseFloat(bill.grand_total).toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-sm pt-2">
              <span>Amount Paid:</span>
              <span>₹{parseFloat(bill.paid_total).toFixed(2)}</span>
            </div>
            <div className="flex justify-between font-bold text-md pt-2 border-t border-black">
              <span>Balance Due:</span>
              <span>₹{parseFloat(bill.due_total).toFixed(2)}</span>
            </div>
          </div>
        </div>

        <div className="text-center text-sm text-gray-500 mt-16 pt-8 border-t">
          <p>Thank you for your business!</p>
          {bill.note && <p className="mt-2 text-black">Note: {bill.note}</p>}
        </div>
      </div>
    </div>
  )
}
