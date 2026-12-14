import { CheckCircle2, Clock3, FolderOpen, ScanSearch } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { EmptyState, ErrorState, LoadingIndicator } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Badge, Card, Table } from '../../components/ui/Surfaces'
import { InvestigatorSnapshot } from '../investigator/InvestigatorSnapshot'
import { caseRoot, caseStatusTones, formatCaseDate, listCases, priorities, statuses } from './cases-api'
import type { CaseRecord } from './cases-api'
import { useCaseResource } from './useCaseResource'

const pageSize = 10

export function ActionLink({ to, children }: { to: string; children: string }) {
  return <Link to={to} className="ui-button" data-variant="primary">{children}</Link>
}

export function CaseList({ overview = false, investigator }: { overview?: boolean; investigator?: { name: string; caseRoot: string } }) {
  const { result, reload, retrySession } = useCaseResource(listCases)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatus] = useState('')
  const [priorityFilter, setPriority] = useState('')
  const [sort, setSort] = useState('updated')
  const [pageIndex, setPageIndex] = useState(0)
  const cases = result && 'data' in result ? result.data : null
  const searchTerm = search.trim().toLowerCase()
  const assignedView = Boolean(investigator)
  const matches = useMemo(() => {
    const filtered = cases?.filter(item =>
      (!statusFilter || item.status === statusFilter)
      && (!priorityFilter || item.priority === priorityFilter)
      && (!searchTerm || `${item.case_number} ${item.title}`.toLowerCase().includes(searchTerm)),
    ) ?? []
    if (!assignedView) return filtered
    const priorityRank = { low: 0, medium: 1, high: 2, critical: 3 }
    return filtered.sort((a, b) => {
      const newestUpdate = Date.parse(b.updated_at) - Date.parse(a.updated_at)
      if (!overview && sort === 'priority') return priorityRank[b.priority] - priorityRank[a.priority] || newestUpdate
      if (!overview && sort === 'oldest') return Date.parse(a.created_at) - Date.parse(b.created_at)
      return newestUpdate
    })
  }, [assignedView, cases, overview, priorityFilter, searchTerm, sort, statusFilter])
  const page = Math.min(pageIndex, Math.max(0, Math.ceil(matches.length / pageSize) - 1))
  const records = overview ? matches.slice(0, 5) : matches.slice(page * pageSize, (page + 1) * pageSize)
  const root = investigator?.caseRoot ?? caseRoot
  const title = investigator ? (overview ? 'Investigator workspace' : 'Assigned cases')
    : (overview ? 'Complainant workspace' : 'My cases')

  return (
    <>
      <header className="case-heading">
        <div>
          <h1>{title}</h1>
          <p>{overview
            ? (investigator ? `Welcome, ${investigator.name}. Review your assigned investigations and their latest activity.`
              : 'Track your complaints and supporting evidence in one place.')
            : 'Search your cases by case number or title.'}</p>
        </div>
        {investigator
          ? overview && <ActionLink to={root}>Open assigned cases</ActionLink>
          : <ActionLink to={`${root}/new`}>Submit a complaint</ActionLink>}
      </header>
      {!result && <LoadingIndicator label="Loading your cases" />}
      {result && 'error' in result && (
        <ErrorState title="Cases unavailable" description={result.error}
          action={<Button onClick={result.unauthorized ? retrySession : reload}>{result.unauthorized ? 'Reconnect' : 'Retry'}</Button>} />
      )}
      {cases && (
        <>
          {overview && (
            <div className="case-stat-grid" aria-label="Your case statistics">
              {([
                [investigator ? 'Assigned cases' : 'Total cases', cases.length, FolderOpen],
                [investigator ? 'Pending · submitted' : 'Submitted', count(cases, 'submitted'), Clock3],
                [investigator ? 'Active · under investigation' : 'Under investigation', count(cases, 'under_investigation'), ScanSearch],
                [investigator ? 'Completed · resolved or closed' : 'Resolved or closed', count(cases, 'resolved') + count(cases, 'closed'), CheckCircle2],
              ] as const).map(([label, value, Icon]) => <Card key={label} className="case-stat">
                <Icon size={19} aria-hidden="true" /><span>{label}</span><strong>{value}</strong>
              </Card>)}
            </div>
          )}
          {!overview && (
            <div className={investigator ? 'case-filters investigation-filters' : 'case-filters'}>
              <Input label="Search cases" type="search" value={search} onChange={event => { setSearch(event.target.value); setPageIndex(0) }} />
              <Select label="Status" value={statusFilter} onChange={event => { setStatus(event.target.value); setPageIndex(0) }}>
                <option value="">All statuses</option>
                {Object.entries(statuses).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </Select>
              {investigator && <Select label="Sort by" value={sort}
                onChange={event => { setSort(event.target.value); setPageIndex(0) }}>
                <option value="updated">Recently updated</option>
                <option value="priority">Highest priority</option>
                <option value="oldest">Oldest submitted</option>
              </Select>}
              <Select label="Priority" value={priorityFilter} onChange={event => { setPriority(event.target.value); setPageIndex(0) }}>
                <option value="">All priorities</option>
                {Object.entries(priorities).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </Select>
            </div>
          )}
          {records.length ? (
            <Table caption={overview ? (investigator ? 'Recent investigation activity' : 'Recent cases')
              : (investigator ? 'Assigned case records' : 'My case records')}>
              <thead><tr><th scope="col">Case</th><th scope="col">Status</th><th scope="col">Priority</th><th scope="col">Updated</th></tr></thead>
              <tbody>
                {records.map(item => (
                  <tr key={item.id}>
                    <td><Link className="auth-link" to={`${root}/${item.id}`}>{item.title}</Link><small>{item.case_number}</small></td>
                    <td><Badge tone={caseStatusTones[item.status]}>{statuses[item.status]}</Badge></td>
                    <td><span className="case-priority" data-priority={item.priority}>{priorities[item.priority]}</span></td>
                    <td>{formatCaseDate(item.updated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          ) : (
            <EmptyState title={cases.length ? 'No matching cases' : (investigator ? 'No assigned cases' : 'No cases yet')}
              description={cases.length ? 'Try a different search or filter.' : (investigator
                ? 'Cases appear here when an administrator assigns them to you.' : 'Submit a complaint to start your first case.')} />
          )}
          {overview && !investigator && cases.length > 0 && <Link className="auth-link" to={root}>View all cases</Link>}
          {overview && investigator && cases.length > 0 && <InvestigatorSnapshot cases={cases} recent={records} />}
          {!overview && matches.length > 0 && (
            <nav className="case-pagination" aria-label="Case pagination">
              <Button variant="secondary" disabled={page === 0} onClick={() => setPageIndex(page - 1)}>Previous</Button>
              <span role="status">{page * pageSize + 1}–{Math.min((page + 1) * pageSize, matches.length)} of {matches.length}</span>
              <Button variant="secondary" disabled={(page + 1) * pageSize >= matches.length} onClick={() => setPageIndex(page + 1)}>Next</Button>
            </nav>
          )}
        </>
      )}
    </>
  )
}

function count(cases: CaseRecord[], status: CaseRecord['status']) {
  return cases.filter(item => item.status === status).length
}
