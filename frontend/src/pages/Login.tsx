import { useState } from 'react'
import type { FormEvent } from 'react'
import { Package } from 'lucide-react'
import { useAuth } from '../auth'
import { ErrorBox, Field, Input, Button, Card } from '../components/ui'

export default function Login() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(username, password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-4">
      <Card className="w-full max-w-sm p-6 shadow-xl shadow-slate-200/40">
        <div className="mb-6 flex flex-col items-center">
          <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-sky-600 text-white shadow-lg shadow-sky-600/20">
            <Package size={24} />
          </div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Shop Billing</h1>
          <p className="mt-1.5 text-sm text-slate-500">Please sign in to your account</p>
        </div>

        <form onSubmit={submit} className="space-y-4">
          <ErrorBox message={error} />

          <Field label="Username">
            <Input
              value={username}
              autoFocus
              autoComplete="username"
              onChange={(e) => setUsername(e.target.value)}
            />
          </Field>

          <Field label="Password">
            <Input
              type="password"
              value={password}
              autoComplete="current-password"
              onChange={(e) => setPassword(e.target.value)}
            />
          </Field>

          <Button
            className="mt-2 w-full"
            disabled={busy || !username || !password}
          >
            {busy ? 'Signing in...' : 'Sign in'}
          </Button>
        </form>
      </Card>
    </div>
  )
}
