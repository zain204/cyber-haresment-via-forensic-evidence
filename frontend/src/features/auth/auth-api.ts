export type UserRole = 'admin' | 'investigator' | 'complainant'

export interface CurrentUser {
  id: string
  full_name: string
  email: string
  phone: string | null
  role: UserRole
}

export interface Credentials {
  email: string
  password: string
}

export interface Registration extends Credentials {
  full_name: string
  phone: string
}

export interface AdminRegistration extends Credentials {
  full_name: string
  confirm_password: string
  setup_key: string
}

export type AdminSetupState = 'available' | 'closed' | 'unconfigured'

export type AuthField = keyof Registration
export type FieldErrors = Partial<Record<AuthField, string>>

export interface Session {
  accessToken: string
  expiresAt: number
  user: CurrentUser
}

export interface AdminProfileChanges {
  full_name?: string
  email?: string
  current_password?: string
  new_password?: string
  confirm_password?: string
}

export type AdminProfileResult =
  | { reauthentication_required: true; user: null }
  | { reauthentication_required: false; user: CurrentUser }

const browserHeaders = { 'X-CHFS-Session': 'browser' }
const validationMessages: Record<AuthField, string> = {
  full_name: 'Enter a name between 2 and 150 characters.',
  email: 'Enter a valid email address.',
  password: 'Enter a password that meets the stated requirements.',
  phone: 'Enter a phone number of up to 30 characters.',
}
let cookieQueue = Promise.resolve()
let activeRefresh: Promise<Session> | undefined

export class AuthApiError extends Error {
  constructor(readonly status: number, readonly fields: FieldErrors = {}, readonly code?: string) {
    super('Authentication request failed.')
  }
}

function record(value: unknown): Record<string, unknown> {
  return value !== null && typeof value === 'object' ? value as Record<string, unknown> : {}
}

function validationErrors(data: unknown): FieldErrors {
  const errors: FieldErrors = {}
  const detail = record(data).detail
  if (!Array.isArray(detail)) return errors

  for (const item of detail) {
    const location = record(item).loc
    const field = Array.isArray(location) ? location.at(-1) : undefined
    const name = field === 'username' ? 'email' : field
    if (typeof name === 'string' && Object.hasOwn(validationMessages, name)) {
      const key = name as AuthField
      errors[key] = validationMessages[key]
    }
  }
  return errors
}

export type ApiRequestOptions = RequestInit & { timeoutMs?: number }

function apiResponse(path: string, { timeoutMs, ...options }: ApiRequestOptions) {
  return fetch(`/api/v1${path}`, {
    cache: 'no-store',
    redirect: 'error',
    credentials: 'omit',
    ...options,
    signal: options.signal
      ? AbortSignal.any([options.signal, AbortSignal.timeout(timeoutMs ?? 30000)])
      : AbortSignal.timeout(timeoutMs ?? 12000),
  })
}

export async function request(path: string, options: ApiRequestOptions): Promise<unknown> {
  const response = await apiResponse(path, options)
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const code = record(record(body).detail).code
    throw new AuthApiError(response.status, validationErrors(body), typeof code === 'string' ? code : undefined)
  }
  return body
}

export async function requestFile(path: string, options: RequestInit): Promise<Blob> {
  const response = await apiResponse(path, options)
  if (!response.ok) {
    await response.body?.cancel()
    throw new AuthApiError(response.status)
  }
  return response.blob()
}

async function withCookieLock<T>(action: () => Promise<T>): Promise<T> {
  if (navigator.locks) return await navigator.locks.request('chfs-browser-session', action)

  const result = cookieQueue.then(action)
  cookieQueue = result.then(() => undefined, () => undefined)
  return result
}

async function establishSession(path: '/auth/login' | '/auth/refresh', body?: URLSearchParams) {
  const tokens = record(await request(path, {
    method: 'POST',
    headers: browserHeaders,
    credentials: 'same-origin',
    body,
  }))
  if (typeof tokens.access_token !== 'string' || typeof tokens.expires_in !== 'number') {
    throw new Error('The authentication response was invalid.')
  }

  const user = record(await request('/users/me', {
    headers: { Authorization: `Bearer ${tokens.access_token}` },
  }))
  if (
    typeof user.id !== 'string' || typeof user.full_name !== 'string' || typeof user.email !== 'string'
    || (user.phone !== null && typeof user.phone !== 'string')
    || (user.role !== 'admin' && user.role !== 'investigator' && user.role !== 'complainant')
  ) throw new Error('The account response was invalid.')

  return {
    accessToken: tokens.access_token,
    expiresAt: Date.now() + tokens.expires_in * 1000,
    user: { id: user.id, full_name: user.full_name, email: user.email, phone: user.phone, role: user.role },
  } satisfies Session
}

export function login(credentials: Credentials, role: UserRole) {
  return withCookieLock(async () => {
    const session = await establishSession('/auth/login', new URLSearchParams({
      username: credentials.email,
      password: credentials.password,
      portal: role,
    }))
    if (session.user.role !== role) {
      await clearBrowserSession()
      throw new AuthApiError(401)
    }
    return session
  })
}

export async function register(data: Registration) {
  await request('/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ...data, phone: data.phone || null }),
  })
}

export async function adminSetupState(signal: AbortSignal): Promise<AdminSetupState> {
  const { state } = record(await request('/auth/admin-setup', { signal }))
  if (state === 'available' || state === 'closed' || state === 'unconfigured') return state
  throw new Error('The administrator setup response was invalid.')
}

export async function registerAdmin(data: AdminRegistration) {
  await request('/auth/admin-setup', {
    method: 'POST',
    headers: { ...browserHeaders, 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
}

export function refresh() {
  activeRefresh ??= withCookieLock(() => establishSession('/auth/refresh')).finally(() => {
    activeRefresh = undefined
  })
  return activeRefresh
}

function clearBrowserSession() {
  return request('/auth/logout', {
    method: 'POST',
    headers: browserHeaders,
    credentials: 'same-origin',
  })
}

export function logout() {
  return withCookieLock(clearBrowserSession)
}

export function saveAdminProfile(accessToken: string, changes: AdminProfileChanges) {
  return withCookieLock(async () => await request('/admin/profile', {
    method: 'PATCH',
    headers: { ...browserHeaders, Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json' },
    credentials: 'same-origin',
    body: JSON.stringify(changes),
  }) as AdminProfileResult)
}

export function workspacePath(role: UserRole) {
  return `/workspace/${role}`
}
