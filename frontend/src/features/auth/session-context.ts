import { createContext, useContext } from 'react'
import type { Credentials, Session } from './auth-api'

export type SessionState =
  | { status: 'loading' | 'anonymous' | 'unavailable' | 'signing-out' | 'logout-failed' }
  | { status: 'authenticated'; session: Session }

interface SessionContextValue {
  state: SessionState
  signIn: (credentials: Credentials) => Promise<void>
  signOut: () => Promise<void>
  retry: () => void
}

export const SessionContext = createContext<SessionContextValue | null>(null)

export function useSession() {
  const session = useContext(SessionContext)
  if (!session) throw new Error('The session provider is missing.')
  return session
}
