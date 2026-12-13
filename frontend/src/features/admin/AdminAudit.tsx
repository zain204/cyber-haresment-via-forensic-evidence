import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Table } from '../../components/ui/Surfaces'
import { formatCaseDate, isCaseId } from '../complainant/cases-api'
import { useCaseResource } from '../complainant/useCaseResource'
import { AdminPagination, AdminResult, adminPageSize } from './AdminControls'
import { auditActions, readAudit } from './admin-api'
import type { AuditEvent } from './admin-api'

export function AdminAuditTable({ records, caseFields = false }: { records: AuditEvent[]; caseFields?: boolean }) {
  if (!records.length) return <EmptyState title="No audit events" description="Recorded events matching this view will appear here." />
  return <Table caption="Audit events">
    <thead><tr><th scope="col">Time</th><th scope="col">Action</th><th scope="col">Actor ID</th><th scope="col">Resource</th></tr></thead>
    <tbody>{records.map(event => <tr key={event.id}>
      <td><time dateTime={event.created_at}>{formatCaseDate(event.created_at)}</time></td>
      <td><code>{event.action}</code>
        {caseFields && event.action === 'case.update' && Array.isArray(event.details?.changed_fields)
          && event.details.changed_fields.filter(field => field === 'status' || field === 'priority').map(field => (
            <small key={field}>{field === 'status' ? 'Status changed' : 'Priority changed'}</small>
          ))}
      </td>
      <td>{event.user_id ?? '—'}</td>
      <td>{event.resource_type ?? '—'}{event.resource_id && <small>{event.resource_id}</small>}</td>
    </tr>)}</tbody>
  </Table>
}

export function AdminAudit() {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(0)
  const [error, setError] = useState('')
  const actions = useCaseResource(auditActions)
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
      if (value) filters.set(key, value)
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
    <form className="case-form" onSubmit={filter} onReset={() => { setPage(0); setQuery(''); setError('') }}>
      <div className="case-filters">
        <Input label="Action" name="action" list="admin-actions" maxLength={100} description="Use the exact action name." />
        <datalist id="admin-actions">{actions.result && 'data' in actions.result && actions.result.data.map(action => <option key={action} value={action} />)}</datalist>
        <Input label="Actor ID" name="user_id" maxLength={36} />
        <Select label="Resource filter" name="resource_type">
          <option value="">All resource types</option><option value="user">User</option><option value="case">Case</option>
          <option value="evidence">Evidence</option><option value="report">Report</option>
        </Select>
        <Input label="Resource ID" name="resource_id" maxLength={64} />
        <Input label="From date" name="date_from" type="date" />
        <Input label="To date" name="date_to" type="date" />
      </div>
      {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
      <div className="investigation-actions">
        <Button type="submit">Apply filters</Button><Button type="reset" variant="secondary">Clear filters</Button>
      </div>
    </form>
    <AdminResult resource={resource} label="audit events">{data => <>
      <AdminAuditTable records={data.items} />
      <AdminPagination label="Audit pagination" total={data.total} page={page} onPage={setPage} />
    </>}</AdminResult>
  </>
}
