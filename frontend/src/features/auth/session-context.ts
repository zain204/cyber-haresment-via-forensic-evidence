import { createContext, useContext } from 'react'
import type { AdminProfileResult, Credentials, Session, UserRole } from './auth-api'

export type SessionState =
  | { status: 'loading' | 'unavailable' | 'signing-out' | 'logout-failed' }
  | { status: 'anonymous'; adminCredentialsUpdated?: boolean }
  | { status: 'authenticated'; session: Session }

interface SessionContextValue {
  state: SessionState
  signIn: (credentials: Credentials, role: UserRole) => Promise<void>
  signOut: () => Promise<void>
  applyAdminProfile: (result: AdminProfileResult) => void
  retry: () => void
}

export const SessionContext = createContext<SessionContextValue | null>(null)

export function useSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error('The session provider is missing.')
  return session
}
