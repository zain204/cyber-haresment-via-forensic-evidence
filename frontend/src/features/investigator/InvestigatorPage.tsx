import { Card } from '../../components/ui/Surfaces'
import type { CurrentUser } from '../auth/auth-api'
import { CaseList } from '../complainant/CaseList'
import { InvestigationDetail } from './InvestigationDetail'
import { investigationRoot } from './investigation-api'

export type InvestigatorSection = 'Overview' | 'Assigned cases' | 'Investigation details' | 'Profile'

export function InvestigatorPage({ section, path, user }: { section: InvestigatorSection; path: string; user: CurrentUser }) {
  switch (section) {
    case 'Overview':
    case 'Assigned cases':
      return <CaseList key={section} overview={section === 'Overview'}
        investigator={{ name: user.full_name, caseRoot: investigationRoot }} />
    case 'Investigation details':
      return <InvestigationDetail key={path} id={path.slice('cases/'.length)} />
    case 'Profile':
      return (
        <>
          <header className="case-heading"><div><h1>Investigator profile</h1><p>Your registered account and workspace permissions.</p></div></header>
          <Card className="case-panel" role="region" aria-label="Signed-in account">
            <h2>Signed-in account</h2>
            <dl className="case-details">
              <dt>Full name</dt><dd>{user.full_name}</dd>
              <dt>Email address</dt><dd>{user.email}</dd>
              <dt>Phone number</dt><dd>{user.phone || 'Not provided'}</dd>
              <dt>Role</dt><dd>Investigator</dd>
            </dl>
          </Card>
          <Card className="case-panel">
            <h2>Workspace permissions</h2>
            <ul>
              <li>Review cases with an active assignment.</li>
              <li>Update case priority and move investigations through permitted status transitions.</li>
              <li>Upload evidence to open cases and access, download, or verify authorized evidence.</li>
            </ul>
          </Card>
        </>
      )
  }
}
