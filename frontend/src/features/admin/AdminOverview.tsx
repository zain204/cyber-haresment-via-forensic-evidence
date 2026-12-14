import { CheckCircle2, Clock3, Fingerprint, FolderOpen, ScanSearch, UsersRound } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Surfaces'
import { formatCaseDate, priorities, statuses } from '../complainant/cases-api'
import { useCaseResource } from '../complainant/useCaseResource'
import { AdminAuditTable } from './AdminAudit'
import { AdminResult } from './AdminControls'
import { adminRoot, assignmentSummaryLimit, readAudit, readStatistics, recentAssignmentRows, roles } from './admin-api'

const integrity = { unverified: 'Unverified', verified: 'Verified', tampered: 'Integrity failure' }
const loadRecent = (token: string, signal: AbortSignal) => readAudit(token, signal, new URLSearchParams({ limit: '6' }))
const total = (counts: Record<string, number>) => Object.values(counts).reduce((sum, value) => sum + value, 0)

function Distribution({ title, labels, values }: { title: string; labels: Record<string, string>; values: Record<string, number> }) {
  const count = total(values)
  return (
    <Card className="case-panel admin-chart">
      <h2>{title}<span>{count}</span></h2>
      <dl>
        {Object.entries(labels).map(([key, label]) => (
          <div key={key}>
            <dt>{label}</dt>
            <dd><meter aria-hidden="true" max={Math.max(1, count)} value={values[key] ?? 0} /><span>{values[key] ?? 0}</span></dd>
          </div>
        ))}
      </dl>
    </Card>
  )
}

export function AdminOverview({ name }: { name: string }) {
  const stats = useCaseResource(readStatistics)
  const activity = useCaseResource(loadRecent)
  const [showCoverage, setShowCoverage] = useState(false)
  return <>
    <header className="case-heading">
      <div><h1>Administrator workspace</h1><p>Welcome, {name}. Review system activity, accounts, and case assignments.</p></div>
      <div className="investigation-actions">
        <Link className="ui-button" data-variant="primary" to={`${adminRoot}/cases`}>Manage cases</Link>
        <Link className="ui-button" data-variant="secondary" to={`${adminRoot}/users`}>Manage users</Link>
      </div>
    </header>
    <AdminResult resource={stats} label="system statistics">{data => <>
      <div className="case-stat-grid" aria-label="System statistics">
        {([
          ['Registered users', data.users_active + data.users_inactive, UsersRound],
          ['Submitted cases', total(data.cases_by_status), FolderOpen],
          ['Pending', data.cases_by_status.submitted ?? 0, Clock3],
          ['Under investigation', data.cases_by_status.under_investigation ?? 0, ScanSearch],
          ['Resolved or closed', (data.cases_by_status.resolved ?? 0) + (data.cases_by_status.closed ?? 0), CheckCircle2],
          ['Evidence files', data.evidence_total, Fingerprint],
        ] as const).map(([label, value, Icon]) => <Card className="case-stat" key={label}>
          <Icon size={19} aria-hidden="true" /><span>{label}</span><strong>{value}</strong>
        </Card>)}
      </div>
      <div className="admin-chart-grid">
        <Distribution title="Accounts by role" labels={roles} values={data.users_by_role} />
        <Distribution title="Cases by status" labels={statuses} values={data.cases_by_status} />
        <Distribution title="Cases by priority" labels={priorities} values={data.cases_by_priority} />
        <Distribution title="Evidence integrity" labels={integrity} values={data.evidence_by_integrity} />
      </div>
      <p className="admin-context">{data.failed_logins_last_24h} failed sign-in attempts in the past 24 hours · Updated {formatCaseDate(data.generated_at)}</p>
    </>}</AdminResult>
    <Card className="case-panel">
      <h2>Case assignment coverage</h2>
      <div><Button variant="secondary" aria-expanded={showCoverage} aria-controls="assignment-coverage"
        onClick={() => setShowCoverage(value => !value)}>{showCoverage ? 'Hide assignment coverage' : 'Show assignment coverage'}</Button></div>
      <div id="assignment-coverage" hidden={!showCoverage}>{showCoverage && <AssignmentCoverage />}</div>
    </Card>
    <section aria-labelledby="recent-admin-activity">
      <div className="case-heading"><h2 id="recent-admin-activity">Recent system activity</h2>
        <Link className="auth-link" to={`${adminRoot}/audit`}>Open audit logs</Link></div>
      <AdminResult resource={activity} label="recent activity">{data => <AdminAuditTable records={data.items} />}</AdminResult>
    </section>
  </>
}

function AssignmentCoverage() {
  const assignments = useCaseResource(recentAssignmentRows)
  return <AdminResult resource={assignments} label="assignment coverage">{data => {
    const assigned = data.rows.filter(row => row.assignments.some(assignment => assignment.is_active)).length
    return <>
      <p>{data.limited ? `Covers the ${assignmentSummaryLimit} most recently submitted cases.` : 'Covers all cases returned by the server.'}</p>
      <dl className="case-details"><dt>Assigned</dt><dd>{assigned}</dd><dt>Unassigned</dt><dd>{data.rows.length - assigned}</dd></dl>
    </>
  }}</AdminResult>
}
