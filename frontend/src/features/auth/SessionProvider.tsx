import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { AuthApiError, login, logout, refresh } from './auth-api'
import type { AdminProfileResult, Credentials, UserRole } from './auth-api'
import { SessionContext } from './session-context'
import type { SessionState } from './session-context'

export function SessionProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ status: 'loading' })
  const operation = useRef(0)
  const channel = useRef<BroadcastChannel | null>(null)

  const restore = useCallback(() => {
    const generation = ++operation.current
    void refresh().then(
      session => {
        if (generation === operation.current) setState({ status: 'authenticated', session })
      },
      (error: unknown) => {
        if (generation === operation.current) {
          setState({ status: error instanceof AuthApiError && error.status === 401 ? 'anonymous' : 'unavailable' })
        }
      },
    )
  }, [])

  useEffect(() => {
    restore()
    const updates = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel('chfs-session')
    channel.current = updates
    if (updates) {
      updates.onmessage = event => {
        if (event.data === 'session-cleared' || event.data === 'admin-credentials-updated') {
          operation.current += 1
          setState({ status: 'anonymous', adminCredentialsUpdated: event.data === 'admin-credentials-updated' })
        }
      }
    }

    return () => {
      operation.current += 1
      updates?.close()
      channel.current = null
    }
  }, [restore])

  useEffect(() => {
    if (state.status !== 'authenticated') return

    const expiresAt = state.session.expiresAt
    const timer = window.setTimeout(restore, Math.max(0, expiresAt - Date.now()))
    return () => window.clearTimeout(timer)
  }, [restore, state])

  async function signIn(credentials: Credentials, role: UserRole) {
    const generation = ++operation.current
    const session = await login(credentials, role)
    channel.current?.postMessage('session-cleared')
    if (generation === operation.current) setState({ status: 'authenticated', session })
  }

  async function signOut() {
    const generation = ++operation.current
    setState({ status: 'signing-out' })
    try {
      await logout()
      channel.current?.postMessage('session-cleared')
      if (generation === operation.current) setState({ status: 'anonymous' })
    } catch {
      if (generation === operation.current) setState({ status: 'logout-failed' })
    }
  }

  function retry() {
    setState({ status: 'loading' })
    restore()
  }

  function applyAdminProfile(result: AdminProfileResult) {
    if (result.reauthentication_required) {
      operation.current += 1
      channel.current?.postMessage('admin-credentials-updated')
      setState({ status: 'anonymous', adminCredentialsUpdated: true })
      return
    }
    setState(current => current.status === 'authenticated' && current.session.user.id === result.user.id
      ? { status: 'authenticated', session: { ...current.session, user: result.user } }
      : current)
  }

  return <SessionContext.Provider value={{ state, signIn, signOut, retry, applyAdminProfile }}>{children}</SessionContext.Provider>
}
