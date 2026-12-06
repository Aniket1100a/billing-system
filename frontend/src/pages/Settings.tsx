import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { ErrorBox, Field, PageHeader, Input, Button, Card } from '../components/ui'
import { AlertTriangle, Download, Upload } from 'lucide-react'

interface ShopProfile {
  shop_name: string
  phone: string
  address: string
  gstin: string
}

export default function Settings() {
  const { user } = useAuth()

  if (!user?.has_owner_pin) {
    return <div className="p-8 text-center text-slate-500 mt-10">Please setup your Owner PIN from Reports section first.</div>
  }

  return (
    <div className="animate-in fade-in duration-300 pb-8 px-4 md:px-6 pt-6">
      <PageHeader title="Settings" subtitle="Manage your shop profile and application preferences" />
      <div className="max-w-3xl space-y-6">
        <ShopProfileSettings />
        <DataBackup />
        <DangerZone />
      </div>
    </div>
  )
}

function ShopProfileSettings() {
  const [profile, setProfile] = useState<ShopProfile>({
    shop_name: '', phone: '', address: '', gstin: ''
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [saved, setSaved] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api<ShopProfile>('/auth/settings/')
      .then(setProfile)
      .catch(err => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  const set = (k: keyof ShopProfile) => (e: { target: { value: string } }) => {
    setProfile({ ...profile, [k]: e.target.value })
    setSaved(false)
  }

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api('/auth/settings/', { method: 'POST', body: profile })
      setSaved(true)
      setTimeout(() => setSaved(false), 3000)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save settings.')
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="p-8 text-center text-slate-500">Loading settings...</div>

  return (
    <Card className="p-6">
      <h3 className="text-lg font-bold text-slate-900 mb-4">Shop Profile</h3>
      <form onSubmit={submit} className="space-y-4">
        <ErrorBox message={error} />

        <div className="grid gap-4 md:grid-cols-2">
          <Field label="Shop Name">
            <Input value={profile.shop_name} onChange={set('shop_name')} required />
          </Field>
          <Field label="Phone">
            <Input value={profile.phone} onChange={set('phone')} required />
          </Field>
          <div className="md:col-span-2">
            <Field label="Address (Appears on Bills & Prints)">
              <Input value={profile.address} onChange={set('address')} required />
            </Field>
          </div>
          <Field label="GSTIN (Optional)">
            <Input value={profile.gstin} onChange={set('gstin')} />
          </Field>
        </div>

        <div className="flex justify-end pt-2">
          <Button disabled={busy} className={saved ? "bg-emerald-600 hover:bg-emerald-700" : ""}>
            {busy ? 'Saving...' : saved ? '✓ Saved Successfully' : 'Save Profile'}
          </Button>
        </div>
      </form>
    </Card>
  )
}

function DataBackup() {
  const [password, setPassword] = useState('')
  const [backup, setBackup] = useState<Record<string, unknown> | null>(null)
  const [fileName, setFileName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function exportData() {
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const data = await api<Record<string, unknown>>('/auth/export-data/')
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      const date = new Date().toISOString().slice(0, 10)
      link.href = url
      link.download = `shop-billing-backup-${date}.json`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
      setSuccess(`Backup exported successfully (${String(data.record_count ?? 0)} records).`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not export data.')
    } finally {
      setBusy(false)
    }
  }

  async function importData(e: FormEvent) {
    e.preventDefault()
    if (!backup) {
      setError('Please select a backup JSON file.')
      return
    }
    if (!password) {
      setError('Enter your login password to confirm import.')
      return
    }

    setBusy(true)
    setError('')
    setSuccess('')
    try {
      const result = await api<{ detail: string; imported: number; rejected: unknown[] }>('/auth/import-data/', {
        method: 'POST',
        body: { password, backup },
      })
      setSuccess(`${result.detail} Imported ${result.imported} records.`)
      setPassword('')
      setBackup(null)
      setFileName('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not import backup.')
    } finally {
      setBusy(false)
    }
  }

  async function selectFile(file: File | undefined) {
    setError('')
    setSuccess('')
    setBackup(null)
    setFileName(file?.name || '')
    if (!file) return
    try {
      const parsed = JSON.parse(await file.text())
      if (typeof parsed !== 'object' || parsed === null) throw new Error('Invalid backup file.')
      setBackup(parsed)
    } catch {
      setError('The selected file is not valid JSON.')
    }
  }

  return (
    <Card className="p-6">
      <h3 className="text-lg font-bold text-slate-900 mb-1">Backup & Restore</h3>
      <p className="text-sm text-slate-500 mb-5">Export all shop data to a JSON file or restore a previous export.</p>

      <ErrorBox message={error} />
      {success && <div className="p-3 mb-4 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">{success}</div>}

      <div className="flex flex-col gap-4 md:flex-row md:items-start">
        <div className="flex-1 rounded-lg border border-slate-200 p-4">
          <h4 className="font-semibold text-slate-800 mb-2">Export data</h4>
          <p className="text-xs text-slate-500 mb-3">Downloads customers, suppliers, products, bills, payments, purchases, stock movements, returns, and settings.</p>
          <Button type="button" variant="secondary" onClick={exportData} disabled={busy}>
            <Download size={16} className="mr-2" /> Export JSON Backup
          </Button>
        </div>

        <form onSubmit={importData} className="flex-1 rounded-lg border border-amber-200 bg-amber-50/30 p-4">
          <h4 className="font-semibold text-slate-800 mb-2">Import / Restore data</h4>
          <p className="text-xs text-slate-500 mb-3">Import replaces the current business data. Export a backup first.</p>
          <div className="space-y-3">
            <Input
              type="file"
              accept="application/json,.json"
              onChange={e => {
                const input = e.target as HTMLInputElement
                void selectFile(input.files?.[0])
              }}
              aria-label="Select backup file"
            />
            {fileName && <p className="text-xs text-slate-600 truncate">Selected: {fileName}</p>}
            <Field label="Login Password">
              <Input type="password" value={password} onChange={e => setPassword(e.target.value)} required placeholder="Confirm restore" />
            </Field>
            <Button type="submit" variant="secondary" disabled={busy || !backup || !password}>
              <Upload size={16} className="mr-2" /> {busy ? 'Importing...' : 'Import & Replace Data'}
            </Button>
          </div>
        </form>
      </div>
    </Card>
  )
}

function DangerZone() {
  const [password, setPassword] = useState('')
  const [showConfirm, setShowConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  async function handleReset(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setSuccess('')
    try {
      await api('/auth/reset-data/', { method: 'POST', body: { password } })
      setSuccess('All data has been permanently deleted. Please reload the page.')
      setPassword('')
      setShowConfirm(false)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="p-6 border-red-200 bg-red-50/20">
      <div className="flex justify-between items-start mb-4">
        <div>
          <h3 className="text-lg font-bold text-red-700 flex items-center gap-2">
            <AlertTriangle size={18} /> Danger Zone
          </h3>
          <p className="text-sm text-slate-600 mt-1">
            Factory reset. This will completely wipe all customers, suppliers, inventory, bills, payments, and history.
            <strong> This action cannot be undone.</strong>
          </p>
        </div>
      </div>

      <ErrorBox message={error} />
      {success && <div className="p-3 mb-4 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-700 text-sm font-semibold">{success}</div>}

      {!showConfirm ? (
        <Button variant="danger" className="text-red-600 border-red-200 hover:bg-red-50 hover:border-red-300" onClick={() => setShowConfirm(true)}>
          Factory Reset Data
        </Button>
      ) : (
        <form onSubmit={handleReset} className="mt-4 p-4 border border-red-200 rounded-lg bg-white">
          <p className="font-bold text-red-600 mb-3">Are you absolutely sure?</p>
          <Field label="Enter Login Password to confirm">
            <Input
              type="password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              required
              placeholder="Your admin password"
            />
          </Field>
          <div className="flex gap-3 mt-4">
            <Button type="button" variant="secondary" onClick={() => { setShowConfirm(false); setPassword(''); setError(''); }}>
              Cancel
            </Button>
            <Button type="submit" className="bg-red-600 hover:bg-red-700 text-white" disabled={busy || !password}>
              {busy ? 'Deleting...' : 'Yes, Delete Everything'}
            </Button>
          </div>
        </form>
      )}
    </Card>
  )
}
