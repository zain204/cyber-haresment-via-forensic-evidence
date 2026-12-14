import {
  ClipboardList, Download, FileText, Fingerprint, FolderOpen, LogIn, LogOut,
  RefreshCw, ScanSearch, ShieldAlert, Upload, UserPlus, UsersRound,
} from 'lucide-react'
import { Dialog } from '../../components/ui/Overlays'
import { Reference } from '../../components/ui/Reference'
import { useSession } from '../auth/session-context'
import { formatLabel, shortReference } from '../labels'
import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Table } from '../../components/ui/Surfaces'
import { formatCaseDate, isCaseId } from '../complainant/cases-api'
import { useCaseResource } from '../complainant/useCaseResource'
import { AdminPagination, AdminResult, adminPageSize } from './AdminControls'
import { auditActions, listAccounts, readAudit, roles } from './admin-api'
import type { Account, AuditEvent } from './admin-api'

const icons = new Map([
  ['auth.login', LogIn], ['auth.logout', LogOut], ['auth.register', UserPlus],
  ['auth.login_failed', ShieldAlert], ['auth.token_refresh', RefreshCw],
  ['auth.token_replay', ShieldAlert], ['report.integrity_failed', ShieldAlert],
  ['evidence.upload', Upload], ['evidence.download', Download], ['report.download', Download],
])

async function loadActorNames(token: string, signal: AbortSignal) {
  const accounts = await listAccounts(token, signal)
  return new Map(accounts.map(({ id, full_name, role }) => [id, { full_name, role }] as const))
}

const groups = new Map([
  ['auth', { name: 'Authentication', Icon: Fingerprint }],
  ['admin', { name: 'Administration', Icon: UsersRound }],
  ['user', { name: 'Accounts', Icon: UsersRound }],
  ['case', { name: 'Cases', Icon: FolderOpen }],
  ['evidence', { name: 'Evidence', Icon: ScanSearch }],
  ['analysis', { name: 'Analysis', Icon: ScanSearch }],
  ['report', { name: 'Reports', Icon: FileText }],
])

function activityTitle(event: AuditEvent) {
  if (event.action === 'evidence.verify') {
    if (event.details?.matches === true) return 'Evidence Integrity Verified'
    if (event.details?.matches === false) return 'Evidence Integrity Check Failed'
  }
  return formatLabel(event.action)
}

function resourceNumber(event: AuditEvent, caseNumber?: string) {
  const type = event.resource_type
  const number = type === 'case' ? caseNumber ?? event.details?.case_number
    : type === 'evidence' ? event.details?.evidence_number
    : type === 'report' ? event.details?.report_number : null
  return typeof number === 'string' && number ? number : null
}

function EventDetails({ event }: { event: AuditEvent }) {
  const fields = event.details?.changed_fields
  return <Dialog title={activityTitle(event)} description={formatCaseDate(event.created_at)}
    trigger={<Button size="small" variant="secondary" aria-label={`Details for ${activityTitle(event)}`}>Details</Button>}>
    <div className="audit-details">
      <p>Recorded action <code>{event.action}</code></p>
      <Reference value={event.id} label="Event ID" />
      {event.user_id && <Reference value={event.user_id} label="Actor ID" />}
      {event.resource_id && <Reference value={event.resource_id} label="Resource ID" />}
      {typeof event.details?.investigator_id === 'string' && <Reference value={event.details.investigator_id} label="Investigator ID" />}
      {typeof event.details?.case_id === 'string' && <Reference value={event.details.case_id} label="Case ID" />}
      {Array.isArray(fields) && <p>Changed fields · {fields.filter(field => typeof field === 'string').map(formatLabel).join(', ')}</p>}
      {typeof event.details?.trigger === 'string' && <p>Check initiated by · {formatLabel(event.details.trigger)}</p>}
      <time dateTime={event.created_at}>{event.created_at}</time>
    </div>
  </Dialog>
}

export function AdminAuditTable({ records, caseNumber, actors }: {
  records: AuditEvent[]
  caseNumber?: string
  actors?: ReadonlyMap<string, Pick<Account, 'full_name' | 'role'>>
}) {
  const { state } = useSession()
  const viewer = state.status === 'authenticated' ? state.session.user : null
  if (!records.length) return <EmptyState title="No audit events" description="No events match this view. Try a wider date range or clear the filters." />
  // Reuse recorded numbers across the current page without querying other resources.
  const numbers = new Map<string, string>()
  for (const event of records) {
    const number = resourceNumber(event, caseNumber)
    if (number && event.resource_id) numbers.set(`${event.resource_type}/${event.resource_id}`, number)
  }
  return <Table caption="Audit events" className="audit-table">
    <thead><tr>{['Activity', 'Actor', 'Resource', 'Local time', 'Record'].map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
    <tbody>{records.map(event => {
      const { name, Icon: GroupIcon } = groups.get(event.action.split('.')[0]) ?? { name: 'Activity', Icon: ClipboardList }
      const Icon = icons.get(event.action) ?? GroupIcon
      const reference = event.resource_id
        ? numbers.get(`${event.resource_type}/${event.resource_id}`) ?? shortReference(event.resource_id)
        : resourceNumber(event, caseNumber)
      const actor = viewer && viewer.id === event.user_id ? viewer : event.user_id && actors?.get(event.user_id)
      const fields = event.details?.changed_fields
      return <tr key={event.id}>
        <td><div className="audit-activity">
          <span className="audit-icon"><Icon size={18} aria-hidden="true" /></span>
          <div><strong data-failure={event.details?.matches === false || event.action.endsWith('_failed') || event.action === 'auth.token_replay'}>{activityTitle(event)}</strong><small>{name}</small>
            {event.action === 'case.update' && Array.isArray(fields) && fields.map(field =>
              field === 'status' || field === 'priority' ? <small key={field}>{formatLabel(field)} changed</small> : null)}
          </div>
        </div></td>
        <td>{actor && actor.full_name.trim() ? <>{actor.full_name}<small>Current role · {roles[actor.role]}</small></> : event.user_id
          ? <>Account<small>{shortReference(event.user_id)}</small></> : 'Not recorded'}</td>
        <td>{event.resource_type ? formatLabel(event.resource_type) : '—'}{reference && <small>{reference}</small>}</td>
        <td><time dateTime={event.created_at}>{formatCaseDate(event.created_at)}</time></td>
        <td><EventDetails event={event} /></td>
      </tr>
    })}</tbody>
  </Table>
}

export function AdminAudit() {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(0)
  const [error, setError] = useState('')
  const actions = useCaseResource(auditActions)
  const directory = useCaseResource(loadActorNames)
  const actors = directory.result && 'data' in directory.result ? directory.result.data : undefined
  const choices = actions.result && 'data' in actions.result ? actions.result.data : []
  const load = useCallback((token: string, signal: AbortSignal) => {
    const filters = new URLSearchParams(query)
    filters.set('limit', String(adminPageSize))
    filters.set('offset', String(page * adminPageSize))
    return readAudit(token, signal, filters)
  }, [page, query])
  const resource = useCaseResource(load)

  function filter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const filters = new URLSearchParams()
    const fields = new FormData(event.currentTarget)
    for (const key of ['action', 'user_id', 'resource_type', 'resource_id']) {
      const value = String(fields.get(key) ?? '').trim()
      if (value) {
        const match = key === 'action' ? choices.find(action => formatLabel(action).toLowerCase() === value.toLowerCase()) : undefined
        filters.set(key, match ?? value)
      }
    }
    if (filters.has('user_id') && !isCaseId(filters.get('user_id') ?? '')) {
      const input = event.currentTarget.elements.namedItem('user_id')
      if (input instanceof HTMLElement) input.focus()
      return setError('Enter a valid actor account ID.')
    }
    const start = String(fields.get('date_from') ?? '')
    const end = String(fields.get('date_to') ?? '')
    if (start && end && start > end) return setError('The start date must be before the end date.')
    if (start) filters.set('date_from', new Date(`${start}T00:00:00`).toISOString())
    if (end) filters.set('date_to', new Date(`${end}T23:59:59.999`).toISOString())
    setError('')
    setPage(0)
    setQuery(filters.toString())
  }

  return <>
    <header className="case-heading"><div><h1>Audit logs</h1><p>Review recorded system events and administrative actions.</p></div></header>
    <form className="case-form audit-filters" onSubmit={filter} onReset={() => { setPage(0); setQuery(''); setError('') }}>
      <div className="case-filters">
        <Input label="Action" name="action" list="admin-actions" maxLength={100} placeholder="Choose an activity" type="search" description="Select a matching activity or enter its exact name." />
        <datalist id="admin-actions">{choices.map(action => <option key={action} value={formatLabel(action)} />)}</datalist>
        <Input label="Actor ID" placeholder="Account identifier" name="user_id" maxLength={36} />
        <Select label="Resource filter" name="resource_type">
          <option value="">All resource types</option><option value="user">User</option><option value="case">Case</option>
          <option value="evidence">Evidence</option><option value="report">Report</option>
        </Select>
        <Input label="Resource ID" placeholder="Record identifier" name="resource_id" maxLength={64} />
        <Input label="From date" name="date_from" type="date" />
        <Input label="To date" name="date_to" type="date" />
      </div>
      {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
      <div className="investigation-actions">
        <Button type="submit">Apply filters</Button><Button type="reset" variant="secondary">Clear filters</Button>
      </div>
    </form>
    <AdminResult resource={resource} label="audit events">{data => <>
      <AdminAuditTable records={data.items} actors={actors} />
      <AdminPagination label="Audit pagination" total={data.total} page={page} onPage={setPage} />
    </>}</AdminResult>
  </>
}
