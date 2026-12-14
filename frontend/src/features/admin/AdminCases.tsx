import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Dialog } from '../../components/ui/Overlays'
import { Badge, Card, Table } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { caseStatusTones, formatCaseDate, listCases, priorities, readCase, statuses } from '../complainant/cases-api'
import type { CaseRecord } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { InvestigationEvidence } from '../investigator/InvestigationEvidence'
import { CaseForensics } from '../forensics/CaseForensics'
import { updateInvestigation } from '../investigator/investigation-api'
import { Reference } from '../../components/ui/Reference'
import { AdminAuditTable } from './AdminAudit'
import { AdminPagination, AdminResult, adminPageSize } from './AdminControls'
import { addAssignment, adminRoot, listAccounts, readAssignments, readAudit, removeAssignment } from './admin-api'
import type { Account, Assignment } from './admin-api'

const casesPath = `${adminRoot}/cases`

function AssignmentBadge({ id }: { id: string }) {
  const load = useCallback((token: string, signal: AbortSignal) => readAssignments(token, id, signal), [id])
  const { result } = useCaseResource(load)
  if (!result) return <span>Checking…</span>
  if ('error' in result) return <span>Unavailable</span>
  const count = result.data.filter(item => item.is_active).length
  return <Badge tone={count ? 'neutral' : 'warning'}>{count ? `Assigned · ${count}` : 'Unassigned'}</Badge>
}

export function AdminCases() {
  const resource = useCaseResource(listCases)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [priority, setPriority] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(0)
  return <>
    <header className="case-heading"><div><h1>Case management</h1><p>Review complaints, case progress and investigator assignments.</p></div></header>
    <div className="case-filters investigation-filters">
      <Input label="Search cases" type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0) }} />
      <Select label="Status" value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}>
        <option value="">All statuses</option>{Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select>
      <Select label="Priority" value={priority} onChange={event => { setPriority(event.target.value); setPage(0) }}>
        <option value="">All priorities</option>{Object.entries(priorities).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select>
      <Select label="Sort cases" value={sort} onChange={event => { setSort(event.target.value); setPage(0) }}>
        <option value="newest">Newest submitted</option><option value="updated">Recently updated</option><option value="title">Title A–Z</option>
      </Select>
    </div>
    <AdminResult resource={resource} label="cases">{cases => {
      const term = search.trim().toLowerCase()
      const records = cases.filter(item => (!status || item.status === status) && (!priority || item.priority === priority)
        && `${item.title} ${item.case_number}`.toLowerCase().includes(term))
      if (sort === 'updated') records.sort((a, b) => Date.parse(b.updated_at) - Date.parse(a.updated_at))
      if (sort === 'title') records.sort((a, b) => a.title.localeCompare(b.title))
      const current = Math.min(page, Math.max(0, Math.ceil(records.length / adminPageSize) - 1))
      return records.length ? <>
        <Table caption="Cases and assignments">
          <thead><tr><th scope="col">Case</th><th scope="col">Status</th><th scope="col">Priority</th><th scope="col">Assignment</th><th scope="col">Updated</th></tr></thead>
          <tbody>{records.slice(current * adminPageSize, (current + 1) * adminPageSize).map(item => <tr key={item.id}>
            <td><Link className="auth-link" to={`${casesPath}/${item.id}`}>{item.title}</Link><small>{item.case_number}</small></td>
            <td><Badge tone={caseStatusTones[item.status]}>{statuses[item.status]}</Badge></td><td><span className="case-priority" data-priority={item.priority}>{priorities[item.priority]}</span></td><td><AssignmentBadge id={item.id} /></td>
            <td>{formatCaseDate(item.updated_at)}</td>
          </tr>)}</tbody>
        </Table>
        <AdminPagination label="Case pagination" total={records.length} page={current} onPage={setPage} />
      </> : <EmptyState title="No matching cases" description="Try a different search or filter." />
    }}</AdminResult>
  </>
}

function CaseProgress({ record, onSaved }: { record: CaseRecord; onSaved: () => void }) {
  const [open, setOpen] = useState(false)
  const { busy, error, setError, submit } = useCaseMutation()
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const status = fields.get('status') as CaseRecord['status']
    const priority = fields.get('priority') as CaseRecord['priority']
    if (!Object.hasOwn(statuses, status) || !Object.hasOwn(priorities, priority)) return setError('Choose a valid status and priority.')
    const changes = { ...(status !== record.status ? { status } : {}), ...(priority !== record.priority ? { priority } : {}) }
    if (!Object.keys(changes).length) return setError('Choose a different status or priority.')
    const updated = await submit((token, signal) => updateInvestigation(token, record.id, changes, signal),
      'The case update could not be confirmed. Refresh before retrying.')
    if (updated) { setOpen(false); onSaved() }
  }
  return <Dialog title="Update case" description={`Confirm the status and priority for ${record.case_number}.`}
    open={open} onOpenChange={value => { if (!busy) { setError(''); setOpen(value) } }} trigger={<Button>Update case</Button>}>
    <form className="case-form" onSubmit={event => void save(event)} aria-busy={busy}>
      <Select label="Case status" name="status" defaultValue={record.status}>
        {Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select>
      <Select label="Case priority" name="priority" defaultValue={record.priority}>
        {Object.entries(priorities).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </Select>
      {error && <p className="auth-notice" role="alert" data-tone="error">{error}</p>}
      <div className="investigation-actions">
        <Button variant="secondary" disabled={busy} onClick={() => setOpen(false)}>Cancel</Button>
        <Button type="submit" disabled={busy}>Confirm case update</Button>
      </div>
    </form>
  </Dialog>
}

function AssignmentDialog({ id, eligible, previous, mode, onChanged, onUncertain }: {
  id: string; eligible: Account[]; previous?: Assignment; mode: 'assign' | 'replace' | 'remove'
  onChanged: (message: string) => void; onUncertain: (message: string) => void
}) {
  const [open, setOpen] = useState(false)
  const { busy, error, setError, submit } = useCaseMutation()
  const labels = { assign: 'Assign investigator', replace: 'Reassign', remove: 'Remove assignment' }
  const description = mode === 'replace'
    ? 'The replacement is assigned first. The current assignment is removed after the replacement is confirmed.'
    : mode === 'remove'
      ? 'The investigator will lose access provided by this assignment. The assignment remains in the case history.'
      : 'The selected investigator will gain access to this case. Assigning a submitted case starts its investigation.'
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const newId = String(new FormData(event.currentTarget).get('investigator') ?? '')
    if (mode !== 'remove' && !eligible.some(user => user.id === newId)) return setError('Select an eligible investigator.')
    let added = false
    let failureMessage = 'The assignment change could not be confirmed. Review the refreshed assignments before retrying.'
    const changed = await submit(async (token, signal) => {
      if (mode !== 'remove') {
        await addAssignment(token, id, newId, signal)
        added = true
      }
      if (previous) await removeAssignment(token, id, previous.investigator_id, signal)
      return true
    }, failureMessage, failure => {
      if (mode === 'replace' && added) {
        failureMessage = 'The replacement was assigned. Removal of the previous assignment could not be confirmed. Review the refreshed assignments.'
      } else if (failure instanceof AuthApiError && failure.status === 409) {
        failureMessage = 'This case is closed or the investigator is already assigned.'
      } else if (failure instanceof AuthApiError && failure.status === 400) {
        failureMessage = 'The selected account is no longer eligible.'
      }
      return failureMessage
    })
    setOpen(false)
    if (changed) {
      onChanged({ assign: 'Investigator assigned.', replace: 'Investigator reassigned.', remove: 'Assignment removed.' }[mode])
    } else onUncertain(failureMessage)
  }
  return <Dialog title={labels[mode]} description={description} open={open}
    onOpenChange={value => { if (!busy) { setError(''); setOpen(value) } }}
    trigger={<Button variant={mode === 'assign' ? 'primary' : 'secondary'} size="small">{labels[mode]}</Button>}>
    <form className="case-form" onSubmit={event => void save(event)} aria-busy={busy}>
      {mode !== 'remove' && <Select label="Eligible investigator" name="investigator" required defaultValue="">
        <option value="" disabled>Choose an investigator</option>
        {eligible.map(user => <option key={user.id} value={user.id}>{user.full_name} · {user.email}</option>)}
      </Select>}
      {error && <p className="auth-notice" role="alert" data-tone="error">{error}</p>}
      <div className="investigation-actions">
        <Button variant="secondary" disabled={busy} onClick={() => setOpen(false)}>Cancel</Button>
        <Button type="submit" disabled={busy}>{busy ? 'Saving…' : `Confirm ${labels[mode].toLowerCase()}`}</Button>
      </div>
    </form>
  </Dialog>
}

function Assignments({ record, version, onChanged }: { record: CaseRecord; version: number; onChanged: () => void }) {
  const load = useCallback(async (token: string, signal: AbortSignal) => {
    const [assignments, users] = await Promise.all([readAssignments(token, record.id, signal), listAccounts(token, signal)])
    return { assignments, users }
  }, [record.id])
  const resource = useCaseResource(load, version)
  const [notice, setNotice] = useState('')
  const [warning, setWarning] = useState('')
  return <Card className="case-panel">
    <h2>Investigator assignments</h2>
    {notice && <p className="auth-notice" role="status">{notice}</p>}
    {warning && <p className="auth-notice" data-tone="error" role="alert">{warning}</p>}
    <AdminResult resource={resource} label="investigator assignments">{({ assignments, users }) => {
      const current = new Set(assignments.filter(item => item.is_active).map(item => item.investigator_id))
      const eligible = users.filter(user => user.role === 'investigator' && user.is_active && !current.has(user.id))
      const names = new Map(users.map(user => [user.id, user.full_name]))
      const open = record.status !== 'closed'
      const change = (message: string) => { setNotice(message); setWarning(''); onChanged() }
      const uncertain = (message: string) => { setNotice(''); setWarning(message); onChanged() }
      return <>
        {!current.size && <p className="auth-notice">This case is unassigned.</p>}
        {open && (eligible.length
          ? <div><AssignmentDialog id={record.id} eligible={eligible} mode="assign" onChanged={change} onUncertain={uncertain} /></div>
          : <p>No additional active investigator is eligible.</p>)}
        {!open && <p>Closed cases cannot receive new assignments.</p>}
        {assignments.length > 0 && <Table caption="Current and previous assignments">
          <thead><tr><th scope="col">Investigator</th><th scope="col">Assignment</th><th scope="col">Assigned</th><th scope="col">Actions</th></tr></thead>
          <tbody>{assignments.map(item => <tr key={item.id}>
            <td><Link className="auth-link" to={`${adminRoot}/users/${item.investigator_id}`}>{names.get(item.investigator_id) ?? 'View investigator'}</Link>
              {item.assigned_by && (names.has(item.assigned_by)
                ? <small>By {names.get(item.assigned_by)}</small>
                : <Reference label="Assigned by" value={item.assigned_by} />)}</td>
            <td><Badge>{item.is_active ? 'Active' : 'Removed'}</Badge></td><td>{formatCaseDate(item.assigned_at)}</td>
            <td>{item.is_active && <div className="investigation-actions">
              {open && eligible.length > 0 && <AssignmentDialog id={record.id} eligible={eligible} previous={item} mode="replace" onChanged={change} onUncertain={uncertain} />}
              <AssignmentDialog id={record.id} eligible={[]} previous={item} mode="remove" onChanged={change} onUncertain={uncertain} />
            </div>}</td>
          </tr>)}</tbody>
        </Table>}
      </>
    }}</AdminResult>
  </Card>
}

function CaseActivity({ id, version, caseNumber }: { id: string; version: number; caseNumber: string }) {
  const load = useCallback((token: string, signal: AbortSignal) => readAudit(token, signal,
    new URLSearchParams({ resource_type: 'case', resource_id: id, limit: '8' })), [id])
  const resource = useCaseResource(load, version)
  return <Card className="case-panel"><h2>Recent case activity</h2>
    <AdminResult resource={resource} label="case activity">{data => <AdminAuditTable records={data.items} caseNumber={caseNumber} />}</AdminResult>
  </Card>
}

export function AdminCaseDetails({ id }: { id: string }) {
  const load = useCallback((token: string, signal: AbortSignal) => readCase(token, id, signal), [id])
  const [version, setVersion] = useState(0)
  const [notice, setNotice] = useState('')
  const resource = useCaseResource(load, version)
  const refresh = () => setVersion(value => value + 1)
  return <>
    <Link className="auth-link" to={casesPath}>Back to cases</Link>
    <AdminResult resource={resource} label="case details">{({ record, evidence }) => <>
      <header className="case-heading"><div><p>{record.case_number}</p><h1>{record.title}</h1></div>
        <CaseProgress record={record} onSaved={() => { setNotice('Case updated.'); refresh() }} /></header>
      {notice && <p className="auth-notice" role="status">{notice}</p>}
      <Card className="case-panel"><h2>Complaint details</h2><p className="case-description">{record.description}</p>
        <dl className="case-details">
          <dt>Status</dt><dd><Badge tone={caseStatusTones[record.status]}>{statuses[record.status]}</Badge></dd><dt>Priority</dt><dd><span className="case-priority" data-priority={record.priority}>{priorities[record.priority]}</span></dd>
          <dt>Complainant</dt><dd><Link className="auth-link" to={`${adminRoot}/users/${record.complainant_id}`}>View complainant account</Link></dd>
          <dt>Submitted</dt><dd>{formatCaseDate(record.created_at)}</dd><dt>Updated</dt><dd>{formatCaseDate(record.updated_at)}</dd>
          {record.accused_identifier && <><dt>Account or identifier involved</dt><dd>{record.accused_identifier}</dd></>}
          {record.incident_date && <><dt>Incident date</dt><dd>{formatCaseDate(record.incident_date)}</dd></>}
          {record.closed_at && <><dt>Closed</dt><dd>{formatCaseDate(record.closed_at)}</dd></>}
        </dl>
      </Card>
      <Assignments record={record} version={version} onChanged={refresh} />
      <CaseActivity caseNumber={record.case_number} id={id} version={version} />
      <InvestigationEvidence evidence={evidence} onChanged={refresh} />
      <CaseForensics id={id} revision={version} evidenceCount={evidence.length} />
    </>}</AdminResult>
  </>
}
