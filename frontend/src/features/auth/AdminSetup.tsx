import { ArrowRight, LoaderCircle, LockKeyhole } from 'lucide-react'
import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Fields'
import { adminSetupState, AuthApiError, registerAdmin } from './auth-api'
import type { AdminSetupState } from './auth-api'

const adminLogin = '/login?portal=admin'

export function AdminSetup({ busy, onBusyChange }: { busy: boolean; onBusyChange: (busy: boolean) => void }) {
  const [status, setStatus] = useState<AdminSetupState | 'loading' | 'error'>('loading')
  const [error, setError] = useState('')
  const navigate = useNavigate()

  useEffect(() => {
    const controller = new AbortController()
    void adminSetupState(controller.signal).then(setStatus, () => {
      if (!controller.signal.aborted) setStatus('error')
    })
    return () => controller.abort()
  }, [])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || status !== 'available') return
    const form = event.currentTarget
    const fields = new FormData(form)
    const values = {
      full_name: String(fields.get('full_name') ?? '').trim(),
      email: String(fields.get('email') ?? '').trim(),
      password: String(fields.get('password') ?? ''),
      confirm_password: String(fields.get('confirm_password') ?? ''),
      setup_key: String(fields.get('setup_key') ?? '').trim(),
    }
    setError('')
    if (values.password !== values.confirm_password) {
      setError('Enter the same password in both fields.')
      form.querySelector<HTMLInputElement>('[name="confirm_password"]')?.focus()
      return
    }
    if (new TextEncoder().encode(values.password).length > 72 || !/[a-z]/i.test(values.password) || !/\p{Nd}/u.test(values.password)) {
      setError('Use at least 8 characters, with a letter and a number. Maximum 72 bytes.')
      form.querySelector<HTMLInputElement>('[name="password"]')?.focus()
      return
    }
    onBusyChange(true)
    try {
      await registerAdmin(values)
      form.reset()
      void navigate(adminLogin, { replace: true, state: { registered: true } })
    } catch (failure) {
      if (failure instanceof AuthApiError && failure.code === 'admin_setup_closed') {
        setStatus('closed')
      } else if (failure instanceof AuthApiError && failure.status === 429) {
        setError('Too many setup attempts. Wait before trying again.')
      } else {
        setError('Administrator setup could not be completed. Check the entered information and setup key.')
      }
    } finally {
      onBusyChange(false)
    }
  }

  if (status === 'loading') return <p className="auth-notice" role="status">Checking administrator setup…</p>
  if (status !== 'available') return (
    <div className="auth-restricted">
      {status === 'closed' ? <>
        <h2><LockKeyhole size={18} aria-hidden="true" /> Administrator Already Exists</h2>
        <p className="auth-notice">This system supports only one central administrator. Administrator registration is closed.</p>
      </> : <p className="auth-notice" role="status">{status === 'unconfigured'
        ? 'An authorized operator must configure the one-time setup key before registration is available.'
        : 'Administrator setup could not be checked. Reload the page and try again.'}</p>}
      <Link className="ui-button auth-submit" data-variant="primary" data-size="default" to={adminLogin}>
        Go to Admin Login <ArrowRight size={17} aria-hidden="true" />
      </Link>
    </div>
  )

  return <form className="auth-form" aria-busy={busy} onSubmit={event => void submit(event)}>
    {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
    <Input label="Full name" name="full_name" autoComplete="name" minLength={2} maxLength={150} required />
    <Input label="Email address" name="email" type="email" autoComplete="username" maxLength={255} required />
    <Input label="Password" name="password" type="password" autoComplete="new-password" minLength={8} required
      description="Use at least 8 characters, including a letter and a number. Maximum 72 bytes." />
    <Input label="Confirm password" name="confirm_password" type="password" autoComplete="new-password" required />
    <Input label="One-time administrator setup key" name="setup_key" type="password" autoComplete="off" maxLength={128} required />
    <Button type="submit" className="auth-submit" disabled={busy}>
      {busy ? <><LoaderCircle className="ui-spin" size={17} aria-hidden="true" /> Creating account…</>
        : <>Create Administrator Account <ArrowRight size={17} aria-hidden="true" /></>}
    </Button>
  </form>
}
