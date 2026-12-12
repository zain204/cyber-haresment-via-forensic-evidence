import { Shield } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { Card } from '../../components/ui/Surfaces'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'
import { workspacePath } from '../auth/auth-api'
import { SessionFeedback } from '../auth/SessionFeedback'
import { useSession } from '../auth/session-context'
import { WorkspaceLayout } from './WorkspaceLayout'

interface WorkspaceTheme {
  theme: Theme
  onThemeChange: (theme: Theme) => void
}

function AccessLayout({ theme, onThemeChange, children }: WorkspaceTheme & { children: ReactNode }) {
  return (
    <div className="workspace-access">
      <header className="site-header">
        <div className="layout-width site-header__inner">
          <Link to="/" className="site-brand">
            <span className="site-brand__icon"><Shield size={20} aria-hidden="true" /></span>
            Digital Forensics
          </Link>
          <ThemeToggle theme={theme} onChange={onThemeChange} />
        </div>
      </header>
      <main className="layout-width workspace-access__content">{children}</main>
    </div>
  )
}

export function WorkspaceAccess(props: WorkspaceTheme) {
  const { role, '*': remainingPath } = useParams()
  const { state, signOut } = useSession()

  if (state.status === 'anonymous') {
    return <Navigate to="/login" replace state={{ signInRequired: true }} />
  }

  if (state.status !== 'authenticated') {
    return <AccessLayout {...props}><SessionFeedback /></AccessLayout>
  }

  const { user } = state.session
  if (!role) return <Navigate to={workspacePath(user.role)} replace />

  if (role !== user.role) {
    return (
      <AccessLayout {...props}>
        <Card className="auth-panel">
          <h1>Access denied</h1>
          <p>Your account does not have permission to open this workspace.</p>
          <Link to={workspacePath(user.role)} className="auth-link">Open your workspace</Link>
        </Card>
      </AccessLayout>
    )
  }

  if (remainingPath) {
    return (
      <AccessLayout {...props}>
        <Card className="auth-panel">
          <h1>Workspace page unavailable</h1>
          <p>Return to your overview to see the current workspace.</p>
          <Link to={workspacePath(user.role)} className="auth-link">Open your workspace</Link>
        </Card>
      </AccessLayout>
    )
  }

  return (
    <WorkspaceLayout key={user.id} user={user} signOut={signOut} {...props} />
  )
}
