import { Eye, EyeOff } from 'lucide-react'
import { useId, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Fields'
import { Card } from '../../components/ui/Surfaces'
import { AuthApiError, saveAdminProfile } from '../auth/auth-api'
import type { AdminProfileChanges, CurrentUser } from '../auth/auth-api'
import { useSession } from '../auth/session-context'

function PasswordField({ name, label, current = false, description }: {
  name: string; label: string; current?: boolean; description?: string
}) {
  const id = useId()
  const [visible, setVisible] = useState(false)
  const Icon = visible ? EyeOff : Eye
  return <Input id={id} name={name} label={label} type={visible ? 'text' : 'password'} description={description}
    autoComplete={current ? 'current-password' : 'new-password'}
    trailing={<Button variant="ghost" size="icon" className="auth-password__toggle" aria-controls={id}
      aria-label={`${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`} onClick={() => setVisible(value => !value)}>
      <Icon size={19} aria-hidden="true" />
    </Button>} />
}

function saveError(error: unknown) {
  if (error instanceof AuthApiError) {
    switch (error.code) {
      case 'current_password_incorrect': return 'The current password was incorrect.'
      case 'current_password_required': return 'Enter your current password before changing credentials.'
      case 'email_unavailable': return 'That email address is already in use.'
      case 'password_unchanged': return 'Choose a new password different from your current password.'
      case 'verification_limited': return 'Too many failed password checks. Wait before trying again.'
    }
    if (error.status === 401) return 'Your session has ended. Sign in again and review your profile.'
    if (error.status === 422) return 'Review the name, email and password requirements and try again.'
    if (error.status === 429) return 'Too many attempts. Wait before trying again.'
  }
  return 'The change could not be confirmed. Check your profile before trying again.'
}

export function AdminProfile({ user }: { user: CurrentUser }) {
  const { state, applyAdminProfile } = useSession()
  const pending = useRef<AdminProfileChanges | null>(null)
  const formRef = useRef<HTMLFormElement>(null)
  const confirmRef = useRef<HTMLButtonElement>(null)
  const reviewRef = useRef<HTMLButtonElement>(null)
  const [confirming, setConfirming] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [passwordFields, setPasswordFields] = useState(0)

  async function save(changes: AdminProfileChanges) {
    if (busy || state.status !== 'authenticated') return
    setBusy(true)
    setError('')
    try {
      const result = await saveAdminProfile(state.session.accessToken, changes)
      applyAdminProfile(result)
      if (!result.reauthentication_required) setNotice('Profile updated.')
    } catch (failure) {
      setError(saveError(failure))
    } finally {
      pending.current = null
      setConfirming(false)
      setBusy(false)
      setPasswordFields(value => value + 1)
    }
  }

  function review(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || confirming) return
    setNotice('')
    setError('')
    const fields = new FormData(event.currentTarget)
    const fullName = String(fields.get('full_name') ?? '').trim()
    const email = String(fields.get('email') ?? '').trim().toLowerCase()
    const current = String(fields.get('current_password') ?? '')
    const password = String(fields.get('new_password') ?? '')
    const confirmation = String(fields.get('confirm_password') ?? '')
    const emailChanged = email !== user.email
    if ([...fullName].length < 2) return setError('Enter a full name with at least two characters.')
    if (password !== confirmation) return setError('Enter the same new password in both fields.')
    if (password && ([...password].length < 8 || new TextEncoder().encode(password).length > 72
      || !/[a-z]/i.test(password) || !/\p{Nd}/u.test(password))) {
      return setError('Use 8 or more characters with a letter and a number, up to 72 bytes.')
    }
    const changes: AdminProfileChanges = {}
    if (fullName !== user.full_name) changes.full_name = fullName
    if (emailChanged) changes.email = email
    if (password) {
      changes.new_password = password
      changes.confirm_password = confirmation
    }
    if (!Object.keys(changes).length) return setError('Make a change before saving your profile.')
    if (!emailChanged && !password) { void save(changes); return }
    if (!current) {
      formRef.current?.querySelector<HTMLInputElement>('[name="current_password"]')?.focus()
      return setError('Enter your current password before changing credentials.')
    }
    changes.current_password = current
    pending.current = changes
    setConfirming(true)
    requestAnimationFrame(() => confirmRef.current?.focus())
  }

  function cancel() {
    pending.current = null
    setConfirming(false)
    requestAnimationFrame(() => reviewRef.current?.focus())
  }

  return <>
    <header className="case-heading"><div><h1>Administrator profile</h1><p>Manage your account information and sign-in credentials.</p></div></header>
    <Card className="case-panel" role="region" aria-label="Signed-in account"><h2>Signed-in account</h2>
      <dl className="case-details"><dt>Full name</dt><dd>{user.full_name}</dd><dt>Email</dt><dd>{user.email}</dd>
        <dt>Phone</dt><dd>{user.phone || 'Not provided'}</dd><dt>Role</dt><dd>Administrator</dd></dl>
    </Card>
    <Card className="case-panel">
      <h2>Edit profile</h2>
      <form ref={formRef} className="case-form" onSubmit={review} aria-busy={busy}>
        <fieldset className="case-form admin-profile-fields" disabled={busy || confirming}>
          <legend className="sr-only">Profile and sign-in credentials</legend>
          <Input label="Full name" name="full_name" defaultValue={user.full_name} autoComplete="name" maxLength={150} required />
          <Input label="Email address" name="email" type="email" defaultValue={user.email} autoComplete="username" maxLength={255} required />
          <div className="case-form profile-security" key={passwordFields}>
            <h3>Sign-in security</h3>
            <PasswordField name="current_password" label="Current password" current description="Required to change your email or password." />
            <PasswordField name="new_password" label="New password" description="Leave blank to keep your password. Use at least 8 characters, with a letter and a number, up to 72 bytes." />
            <PasswordField name="confirm_password" label="Confirm new password" />
          </div>
        </fieldset>
        {error && <p className="auth-notice" role="alert" data-tone="error">{error}</p>}
        {notice && <p className="auth-notice" role="status" data-tone="success">{notice}</p>}
        {confirming ? <div className="case-form" role="region" aria-label="Confirm credential changes">
          <p className="auth-notice">Saving ends all administrator sessions. Sign in again with your updated credentials.</p>
          <div className="investigation-actions">
            <Button variant="secondary" disabled={busy} onClick={cancel}>Cancel</Button>
            <Button ref={confirmRef} disabled={busy} onClick={() => { if (pending.current) void save(pending.current) }}>
              {busy ? 'Saving…' : 'Confirm and sign out'}
            </Button>
          </div>
        </div> : <div className="investigation-actions">
          <Button ref={reviewRef} type="submit" disabled={busy}>{busy ? 'Saving…' : 'Save changes'}</Button>
        </div>}
      </form>
    </Card>
    <Card className="case-panel"><h2>Administrative permissions</h2>
      <p>Manage registered accounts and investigator assignments, review cases and evidence, and read system audit logs.</p>
      <p>Administrator accounts cannot change their own role or account status.</p>
    </Card>
  </>
}
