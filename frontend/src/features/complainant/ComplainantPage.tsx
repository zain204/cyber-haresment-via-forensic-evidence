import { Card } from '../../components/ui/Surfaces'
import type { CurrentUser } from '../auth/auth-api'
import { CaseDetail } from './CaseDetail'
import { CaseForm } from './CaseForm'
import { CaseList } from './CaseList'

export type ComplainantSection = 'Overview' | 'My cases' | 'New complaint' | 'Case details' | 'Profile'

export function ComplainantPage({ section, path, user }: {
  section: ComplainantSection
  path: string
  user: CurrentUser
}) {
  switch (section) {
    case 'Overview': return <CaseList key="overview" overview />
    case 'My cases': return <CaseList key="cases" />
    case 'New complaint': return <CaseForm />
    case 'Case details': return <CaseDetail key={path} id={path.slice('cases/'.length)} />
    case 'Profile':
      return (
        <>
          <header className="case-heading"><div><h1>Account profile</h1><p>View the information registered for your account.</p></div></header>
          <Card className="case-panel">
            <dl className="case-details">
              <dt>Full name</dt><dd>{user.full_name}</dd>
              <dt>Email address</dt><dd>{user.email}</dd>
              <dt>Phone number</dt><dd>{user.phone || 'Not provided'}</dd>
              <dt>Role</dt><dd>Complainant</dd>
            </dl>
          </Card>
        </>
      )
  }
}
