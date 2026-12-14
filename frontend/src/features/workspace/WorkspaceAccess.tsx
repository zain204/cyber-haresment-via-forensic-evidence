import { lazy, Suspense } from 'react'
import type { ReactNode } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import { Card } from '../../components/ui/Surfaces'
import { LoadingIndicator } from '../../components/ui/Feedback'
import { ProjectLogo } from '../../components/ui/ProjectLogo'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'
import type { AdminSection } from '../admin/AdminPage'
import { workspacePath } from '../auth/auth-api'
import { SessionFeedback } from '../auth/SessionFeedback'
import { useSession } from '../auth/session-context'
import type { ComplainantSection } from '../complainant/ComplainantPage'
import type { InvestigatorSection } from '../investigator/InvestigatorPage'
import { ForensicAssistant } from '../support/ForensicAssistant'
import { WorkspaceLayout } from './WorkspaceLayout'

const AdminPage = lazy(() => import('../admin/AdminPage').then(module => ({ default: module.AdminPage })))
const ComplainantPage = lazy(() => import('../complainant/ComplainantPage').then(module => ({ default: module.ComplainantPage })))
const InvestigatorPage = lazy(() => import('../investigator/InvestigatorPage').then(module => ({ default: module.InvestigatorPage })))

interface WorkspaceTheme {
  theme: Theme
  onThemeChange: (theme: Theme) => void
}

function complainantSection(path: string | undefined): ComplainantSection | undefined {
  if (!path) return 'Overview'
  if (path === 'cases') return 'My cases'
  if (path === 'cases/new') return 'New complaint'
  if (path === 'profile') return 'Profile'
  if (/^cases\/[^/]+$/.test(path)) return 'Case details'
}

function investigatorSection(path: string | undefined): InvestigatorSection | undefined {
  if (!path) return 'Overview'
  if (path === 'cases') return 'Assigned cases'
  if (path === 'profile') return 'Profile'
  if (/^cases\/[^/]+$/.test(path)) return 'Investigation details'
}

function adminSection(path: string | undefined): AdminSection | undefined {
  if (!path) return 'Overview'
  if (path === 'users') return 'Users'
  if (path === 'investigators') return 'Investigators'
  if (path === 'cases') return 'Cases'
  if (path === 'audit') return 'Audit logs'
  if (path === 'profile') return 'Profile'
  if (/^(users|investigators)\/[^/]+$/.test(path)) return 'Account details'
  if (/^cases\/[^/]+$/.test(path)) return 'Case details'
}

function AccessLayout({ theme, onThemeChange, children }: WorkspaceTheme & { children: ReactNode }) {
  return (
    <div className="workspace-access">
      <header className="site-header">
        <div className="layout-width site-header__inner">
          <Link to="/" className="site-brand">
            <ProjectLogo />
            Digital Forensics
          </Link>
          <ThemeToggle theme={theme} onChange={onThemeChange} />
        </div>
      </header>
      <main className="layout-width workspace-access__content">{children}</main>
      <ForensicAssistant />
    </div>
  )
}

export function WorkspaceAccess(props: WorkspaceTheme) {
  const { role, '*': remainingPath } = useParams()
  const { state, signOut } = useSession()

  if (state.status === 'anonymous') {
    if (state.adminCredentialsUpdated) {
      return <Navigate to="/login?portal=admin" replace state={{ adminCredentialsUpdated: true }} />
    }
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

  const complainant = role === 'complainant' ? complainantSection(remainingPath) : undefined
  const investigator = role === 'investigator' ? investigatorSection(remainingPath) : undefined
  const admin = role === 'admin' ? adminSection(remainingPath) : undefined
  if (remainingPath && !complainant && !investigator && !admin) {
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
    <WorkspaceLayout key={user.id} user={user} signOut={signOut} section={complainant ?? investigator ?? admin} {...props}>
      <Suspense fallback={<LoadingIndicator label="Loading workspace" />}>
        {admin && <AdminPage path={remainingPath ?? ''} section={admin} user={user} />}
        {complainant && <ComplainantPage path={remainingPath ?? ''} section={complainant} user={user} />}
        {investigator && <InvestigatorPage path={remainingPath ?? ''} section={investigator} user={user} />}
      </Suspense>
    </WorkspaceLayout>
  )
}
