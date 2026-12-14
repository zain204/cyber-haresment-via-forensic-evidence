import { ArrowRight, Eye, EyeOff, Fingerprint, LoaderCircle, ShieldCheck, UserRound } from 'lucide-react'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Input } from '../../components/ui/Fields'
import { AdminSetup } from './AdminSetup'
import { AuthApiError, register, workspacePath } from './auth-api'
import type { AuthField, FieldErrors, Registration, UserRole } from './auth-api'
import { useSession } from './session-context'

const portals = {
  complainant: {
    label: 'User', title: 'User Portal', Icon: UserRound,
    summary: 'Sign in to report cyber harassment and follow your cases.',
    submit: 'Secure Sign In', guidance: '',
  },
  investigator: {
    label: 'Investigator', title: 'Investigator Portal', Icon: Fingerprint,
    summary: 'Access assigned cases and digital forensic tools.',
    submit: 'Secure Investigator Login',
    guidance: 'Investigator accounts are created or authorized by the system administrator.',
  },
  admin: {
    label: 'Admin', title: 'Administrator Portal', Icon: ShieldCheck,
    summary: 'Access account management, case assignments, and system oversight.',
    submit: 'Secure Admin Login',
    guidance: 'Administrator accounts are provisioned through secure system initialization.',
  },
} satisfies Record<UserRole, { label: string; title: string; Icon: typeof UserRound; summary: string; submit: string; guidance: string }>

const roles = ['complainant', 'investigator', 'admin'] as const

function PortalIcon({ role }: { role: UserRole }) {
  const Icon = portals[role].Icon
  return <Icon size={16} aria-hidden="true" />
}

function portalUrl(page: 'login' | 'register', role: UserRole) {
  return role === 'complainant' ? `/${page}` : `/${page}?portal=${role}`
}

function validate(values: Registration, registration: boolean): FieldErrors {
  const errors: FieldErrors = {}
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/u.test(values.email)) {
    errors.email = 'Enter a valid email address.'
  }
  if (!values.password) {
    errors.password = 'Enter your password.'
  } else if (new TextEncoder().encode(values.password).length > 72) {
    errors.password = 'Your password exceeds the 72-byte limit.'
  } else if (
    registration
    && ([...values.password].length < 8 || !/[a-z]/i.test(values.password) || !/\p{Nd}/u.test(values.password))
  ) {
    errors.password = 'Use at least 8 characters, with a letter and a number.'
  }
  if (registration) {
    if ([...values.full_name].length < 2 || [...values.full_name].length > 150) {
      errors.full_name = 'Enter a name between 2 and 150 characters.'
    }
    if ([...values.phone].length > 30) errors.phone = 'Enter a phone number of up to 30 characters.'
  }
  return errors
}

function focusFirstError(form: HTMLFormElement, errors: FieldErrors) {
  const field = ['full_name', 'email', 'phone', 'password'].find(name => errors[name as AuthField])
  const control = field && form.elements.namedItem(field)
  if (control instanceof HTMLElement) requestAnimationFrame(() => control.focus())
}

function errorMessage(error: unknown): string {
  if (error instanceof AuthApiError) {
    if (error.status === 409 && error.code === 'admin_session_active') {
      return 'An administrator session is already active. Please sign out from the existing session before logging in again.'
    }
    switch (error.status) {
      case 401: return 'Sign-in failed. Check your credentials and selected portal.'
      case 403: return 'This sign-in request was denied. Contact your administrator if you need access.'
      case 409: return 'An account already exists for this email address.'
      case 422: return 'Review the information you entered and try again.'
      case 429: return 'Too many attempts. Wait before trying again.'
    }
  }
  return 'The authentication service could not complete your request. Try again in a moment.'
}

export function AuthPage({ registration = false }: { registration?: boolean }) {
  const { state, signIn } = useSession()
  const navigate = useNavigate()
  const location = useLocation()
  const [params, setParams] = useSearchParams()
  const requestedRole = params.get('portal')
  const role = roles.find(option => option === requestedRole) ?? 'complainant'
  const portal = portals[role]
  const restricted = registration && role !== 'complainant'
  const adminSetup = registration && role === 'admin'
  const [showPassword, setShowPassword] = useState(false)
  const [busy, setBusy] = useState(false)
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState('')

  if (state.status === 'authenticated') return <Navigate to={workspacePath(state.session.user.role)} replace />

  function selectRole(next: UserRole) {
    setErrors({})
    setMessage('')
    setShowPassword(false)
    setParams(next === 'complainant' ? {} : { portal: next }, { replace: true, state: location.state })
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || restricted) return
    const form = event.currentTarget
    const fields = new FormData(form)
    const values: Registration = {
      full_name: String(fields.get('full_name') ?? '').trim(),
      email: String(fields.get('email') ?? '').trim(),
      phone: String(fields.get('phone') ?? '').trim(),
      password: String(fields.get('password') ?? ''),
    }
    const fieldErrors = validate(values, registration)
    setErrors(fieldErrors)
    setMessage('')
    if (Object.keys(fieldErrors).length) {
      setMessage('Review the highlighted fields.')
      focusFirstError(form, fieldErrors)
      return
    }
    setBusy(true)
    try {
      if (registration) {
        await register(values)
        void navigate('/login', { replace: true, state: { registered: true } })
      } else {
        await signIn(values, role)
      }
    } catch (error) {
      if (error instanceof AuthApiError && Object.keys(error.fields).length) {
        setErrors(error.fields)
        focusFirstError(form, error.fields)
      }
      setMessage(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  const passwordId = registration ? 'registration-password' : 'login-password'
  const VisibilityIcon = showPassword ? EyeOff : Eye

  return (
    <section className="auth-panel ui-card" aria-labelledby="auth-title">
      <fieldset className="auth-portals" disabled={busy}>
        <legend>Select a portal</legend>
        <div className="auth-portals__options">
          {roles.map(option => (
            <label className="auth-portals__option" key={option}>
              <input className="sr-only" type="radio" name="auth-portal" value={option}
                checked={role === option} onChange={() => selectRole(option)} />
              <span><PortalIcon role={option} />{portals[option].label}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <div className="auth-form-heading" key={`${registration}-${role}`}>
        <span className="auth-portal-icon"><portal.Icon size={23} aria-hidden="true" /></span>
        <h1 id="auth-title">{registration && !restricted ? 'Create an account' : portal.title}</h1>
        <p>{adminSetup ? 'Set up the central administrator for this system.' : registration
          ? restricted ? 'Registration is restricted for this portal.' : 'Create a complainant account to report cyber harassment and follow your cases.'
          : portal.summary}</p>
      </div>
      {!registration && location.state?.registered === true && (
        <p className="auth-notice" role="status" data-tone="success">Your account is ready. Sign in to continue.</p>
      )}
      {!registration && role === 'admin' && location.state?.adminCredentialsUpdated === true && (
        <p className="auth-notice" role="status" data-tone="success">Credentials updated. Sign in with your updated credentials.</p>
      )}
      {!registration && location.state?.signInRequired === true && (
        <p className="auth-notice" role="status">Sign in to access the workspace.</p>
      )}
      {message && <p className="auth-notice" data-tone="error" role="alert">{message}</p>}
      {adminSetup ? <AdminSetup busy={busy} onBusyChange={setBusy} /> : restricted ? (
        <div className="auth-restricted">
          <p className="auth-notice">{portal.guidance}</p>
          <Link className="ui-button auth-submit" data-variant="primary" data-size="default" to={portalUrl('login', role)}>
            Go to Investigator Login <ArrowRight size={17} aria-hidden="true" />
          </Link>
        </div>
      ) : <form className="auth-form" noValidate aria-busy={busy} key={role} onSubmit={event => void submit(event)}>
        {registration && <Input label="Full name" name="full_name" autoComplete="name" error={errors.full_name} required />}
        <Input label="Email address" name="email" type="email" autoComplete="username" error={errors.email} required />
        {registration && <Input label="Phone number (optional)" name="phone" type="tel" autoComplete="tel" error={errors.phone} />}
          <Input
            id={passwordId}
            label="Password"
            name="password"
            type={showPassword ? 'text' : 'password'}
            autoComplete={registration ? 'new-password' : 'current-password'}
            description={registration ? 'Use at least 8 characters, including a letter and a number. Maximum 72 bytes.' : undefined}
            error={errors.password}
            required
            trailing={<Button variant="ghost" size="icon" className="auth-password__toggle"
              aria-label={showPassword ? 'Hide password' : 'Show password'} aria-controls={passwordId}
              onClick={() => setShowPassword(!showPassword)}>
              <VisibilityIcon size={19} aria-hidden="true" />
            </Button>}
          />
        <Button type="submit" className="auth-submit" disabled={busy}>
          {busy
            ? <><LoaderCircle className="ui-spin" size={17} aria-hidden="true" />{registration ? 'Creating account…' : 'Signing in…'}</>
            : <>{registration ? 'Create account' : portal.submit} <ArrowRight size={17} aria-hidden="true" /></>}
        </Button>
      </form>}
      {busy && !adminSetup && <span className="sr-only" role="status">{registration ? 'Creating account' : 'Signing in'}</span>}
      {!registration && role !== 'complainant' && (
        <p className="auth-notice">{role === 'admin' ? 'Restricted to authorized administrators.' : portal.guidance}</p>
      )}
      {role === 'complainant' && <p className="auth-switch">
        {registration ? 'Already have an account?' : 'Need a complainant account?'}{' '}
        <Link to={registration ? '/login' : '/register'}>
          {registration ? 'Login' : 'Register'}
        </Link>
      </p>}
    </section>
  )
}
