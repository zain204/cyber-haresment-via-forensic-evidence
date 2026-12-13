import { Card } from '../../components/ui/Surfaces'
import type { CurrentUser } from '../auth/auth-api'
import { AdminAccountDetails, AdminAccounts } from './AdminAccounts'
import { AdminAudit } from './AdminAudit'
import { AdminCaseDetails, AdminCases } from './AdminCases'
import { AdminOverview } from './AdminOverview'

export type AdminSection = 'Overview' | 'Users' | 'Investigators' | 'Account details' | 'Cases' | 'Case details' | 'Audit logs' | 'Profile'

export function AdminPage({ user, section, path }: { user: CurrentUser; section: AdminSection; path: string }) {
  switch (section) {
    case 'Overview': return <AdminOverview name={user.full_name} />
    case 'Users': return <AdminAccounts key="users" />
    case 'Investigators': return <AdminAccounts key="investigators" investigators />
    case 'Account details': return <AdminAccountDetails key={path} id={path.split('/')[1]} current={user} investigators={path.startsWith('investigators/')} />
    case 'Cases': return <AdminCases />
    case 'Case details': return <AdminCaseDetails key={path} id={path.split('/')[1]} />
    case 'Audit logs': return <AdminAudit />
    case 'Profile': return <>
      <header className="case-heading"><div><h1>Administrator profile</h1><p>Review your account information and permissions.</p></div></header>
      <Card className="case-panel" role="region" aria-label="Signed-in account"><h2>Signed-in account</h2>
        <dl className="case-details"><dt>Full name</dt><dd>{user.full_name}</dd><dt>Email</dt><dd>{user.email}</dd>
          <dt>Phone</dt><dd>{user.phone || 'Not provided'}</dd><dt>Role</dt><dd>Administrator</dd></dl>
      </Card>
      <Card className="case-panel"><h2>Administrative permissions</h2>
        <p>Manage registered accounts and investigator assignments, review cases and evidence, and read system audit logs.</p>
        <p>Administrator accounts cannot change their own role or account status.</p>
      </Card>
    </>
  }
}
