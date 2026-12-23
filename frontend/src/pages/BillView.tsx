import { ArrowLeft, Printer, Download, MessageCircle } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api, downloadBillPdf, shareBillPdfOnWhatsApp } from '../api'
import type { ShareBillResult } from '../api'
import { ensurePdfFolderPermission } from '../pdfFolder'
import { Card, Button, Badge, ErrorBox, ShareStatusBanner } from '../components/ui'
import { PrintBill } from '../components/PrintBill'

export default function BillView() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [bill, setBill] = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [downloadNote, setDownloadNote] = useState('')
  const [pdfBusy, setPdfBusy] = useState<'download' | 'whatsapp' | null>(null)
  const [shareResult, setShareResult] = useState<ShareBillResult | null>(null)
  const [printing, setPrinting] = useState(false)

  useEffect(() => {
    api(`/billing/bills/${id}/`)
      .then(setBill)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [id])

  if (loading) return <div className="p-8 text-center text-slate-500 mt-10">Loading invoice details...</div>
  if (error || !bill) return <div className="p-8 text-center text-red-500 mt-10">{error || 'Invoice not found.'}</div>

  async function handleDownloadPdf() {
    setPdfBusy('download')
    setActionError('')
    setDownloadNote('')
    try {
      const folderHandle = await ensurePdfFolderPermission()
      const { filename, savedToFolder } = await downloadBillPdf(bill.id, bill.bill_number, folderHandle)
      if (savedToFolder) {
        setDownloadNote(`Saved ${filename} to folder "${savedToFolder}".`)
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not download bill PDF.')
    } finally {
      setPdfBusy(null)
    }
  }

  async function handleWhatsAppShare() {
    setPdfBusy('whatsapp')
    setActionError('')
    setDownloadNote('')
    setShareResult(null)
    try {
      const folderHandle = await ensurePdfFolderPermission()
      const result = await shareBillPdfOnWhatsApp(bill, folderHandle)
      setShareResult(result)
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not prepare PDF for WhatsApp.')
    } finally {
      setPdfBusy(null)
    }
  }

  return (
    <div className="animate-in fade-in duration-300 pb-8 px-4 md:px-6 pt-6">
      <div className="flex flex-wrap items-center gap-4 mb-6">
        <Button variant="secondary" size="sm" onClick={() => navigate(-1)} className="h-9 px-3">
          <ArrowLeft size={16} className="mr-2" /> Back
        </Button>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Invoice {bill.bill_number}</h1>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <Button onClick={() => setPrinting(true)} className="flex items-center">
            <Printer size={16} className="mr-2" /> Print Invoice
          </Button>
          <Button
            variant="secondary"
            disabled={pdfBusy !== null}
            onClick={handleDownloadPdf}
            className="flex items-center"
          >
            <Download size={16} className="mr-2" />
            {pdfBusy === 'download' ? 'Downloading...' : 'Download PDF'}
          </Button>
          <Button
            variant="secondary"
            disabled={pdfBusy !== null}
            onClick={handleWhatsAppShare}
            className="flex items-center text-emerald-700 border-emerald-200 hover:bg-emerald-50"
          >
            <MessageCircle size={16} className="mr-2" />
            {pdfBusy === 'whatsapp' ? 'Attaching PDF...' : 'WhatsApp PDF'}
          </Button>
        </div>
      </div>

      <div className="w-full max-w-4xl mx-auto space-y-4 mb-4">
        <ErrorBox message={actionError} />
        <ShareStatusBanner result={shareResult} onDismiss={() => setShareResult(null)} />
        {downloadNote && !shareResult && (
          <div className="rounded-lg bg-sky-50 px-3 py-2 text-xs text-sky-900 ring-1 ring-sky-600/20">
            {downloadNote}
          </div>
        )}
      </div>

      <Card className="w-full max-w-4xl mx-auto flex flex-col shadow-sm bg-white">
        <div className="flex justify-between items-center p-5 border-b border-slate-100 bg-slate-50/50">
          <div>
            <h2 className="text-xl font-bold text-slate-900">Invoice Details</h2>
            <p className="text-sm text-slate-500">{new Date(bill.created_at).toLocaleString()}</p>
          </div>
        </div>

        <div className="flex-1 p-6 md:p-8 space-y-8">
          <div className="flex justify-between items-start">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-1">Billed To</p>
              <p className="font-semibold text-slate-900 text-lg">{bill.customer_name}</p>
              {bill.customer_phone && <p className="text-sm text-slate-600">{bill.customer_phone}</p>}
            </div>
            <div className="text-right">
              <Badge variant={parseFloat(bill.due_total) > 0 ? 'warning' : 'success'} className="mb-2 px-3 py-1 text-sm">
                {parseFloat(bill.due_total) > 0 ? 'DUE PENDING' : 'PAID IN FULL'}
              </Badge>
              <div className="mt-1">
                {bill.is_gst ? <Badge className="px-2">GST BILL</Badge> : <Badge className="px-2">NON-GST</Badge>}
              </div>
            </div>
          </div>

          <div className="border rounded-xl overflow-hidden shadow-sm">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-slate-500 border-b">
                <tr>
                  <th className="px-5 py-3 font-semibold">Item</th>
                  <th className="px-5 py-3 font-semibold text-right">Qty</th>
                  <th className="px-5 py-3 font-semibold text-right">Rate</th>
                  {bill.is_gst && <th className="px-5 py-3 font-semibold text-right">Tax</th>}
                  <th className="px-5 py-3 font-semibold text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {bill.items?.map((item: any) => (
                  <tr key={item.id} className="hover:bg-slate-50/50">
                    <td className="px-5 py-4">
                      <p className="font-medium text-slate-900">{item.product_name}</p>
                      <p className="text-xs text-slate-500 mt-0.5">{item.unit_type}</p>
                    </td>
                    <td className="px-5 py-4 text-right">{parseFloat(item.quantity).toFixed(2)}</td>
                    <td className="px-5 py-4 text-right">₹{parseFloat(item.selling_rate).toFixed(2)}</td>
                    {bill.is_gst && (
                      <td className="px-5 py-4 text-right">
                        <div>₹{parseFloat(item.tax_amount).toFixed(2)}</div>
                        <div className="text-[10px] text-slate-400 mt-0.5">({parseFloat(item.tax_rate)}%)</div>
                      </td>
                    )}
                    <td className="px-5 py-4 text-right font-bold text-slate-900">₹{parseFloat(item.line_total).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex justify-between items-end">
            <div>
              {bill.customer_total_due !== undefined && parseFloat(bill.customer_total_due) > 0 && (
                <p className="text-base font-bold text-red-600 bg-red-50 px-3 py-1.5 rounded-lg border border-red-100">
                  Pending Balance: ₹{parseFloat(bill.customer_total_due).toFixed(2)}
                </p>
              )}
            </div>

            <div className="w-72 space-y-3 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal:</span>
                <span className="font-medium">₹{parseFloat(bill.subtotal).toFixed(2)}</span>
              </div>
              {bill.is_gst && parseFloat(bill.tax_total) > 0 && (
                <div className="flex justify-between text-slate-600">
                  <span>Tax Amount:</span>
                  <span className="font-medium">₹{parseFloat(bill.tax_total).toFixed(2)}</span>
                </div>
              )}
              <div className="flex justify-between font-bold text-xl text-slate-900 pt-3 border-t border-slate-200">
                <span>Grand Total:</span>
                <span>₹{parseFloat(bill.grand_total).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-emerald-600 pt-3 border-t border-slate-100">
                <span>Amount Paid:</span>
                <span className="font-semibold">₹{parseFloat(bill.paid_total).toFixed(2)}</span>
              </div>
              <div className="flex justify-between font-bold text-amber-600 text-lg">
                <span>Balance Due:</span>
                <span>₹{parseFloat(bill.due_total).toFixed(2)}</span>
              </div>
            </div>
          </div>

          {bill.note && (
            <div className="bg-slate-50 p-4 rounded-xl border border-slate-200 text-sm mt-8">
              <span className="font-bold text-slate-700">Note:</span> <span className="text-slate-600 ml-1">{bill.note}</span>
            </div>
          )}
        </div>
      </Card>

      {printing && <PrintBill bill={bill} onClose={() => setPrinting(false)} />}
    </div>
  )
}
