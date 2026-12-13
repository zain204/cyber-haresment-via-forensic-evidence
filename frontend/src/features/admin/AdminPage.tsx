import type { CurrentUser } from '../auth/auth-api'
import { AdminAccountDetails, AdminAccounts } from './AdminAccounts'
import { AdminAudit } from './AdminAudit'
import { AdminCaseDetails, AdminCases } from './AdminCases'
import { AdminOverview } from './AdminOverview'
import { AdminProfile } from './AdminProfile'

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
    case 'Profile': return <AdminProfile user={user} />
  }
}
