import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { ErrorState, LoadingIndicator } from '../../components/ui/Feedback'
import { Select } from '../../components/ui/Fields'
import { timelineTitle } from '../labels'
import { Badge, Card } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { EvidenceForm } from '../complainant/EvidenceForm'
import { caseStatusTones, formatCaseDate, priorities, readCase, statuses } from '../complainant/cases-api'
import type { CaseRecord } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { CaseForensics } from '../forensics/CaseForensics'
import { InvestigationEvidence } from './InvestigationEvidence'
import { investigationRoot, recentActivity, statusTransitions, updateInvestigation } from './investigation-api'

function ProgressForm({ record, onSaved, onStale }: { record: CaseRecord; onSaved: () => void; onStale: () => void }) {
  const { busy, error, setError, submit } = useCaseMutation()
  const [status, setStatus] = useState(record.status)
  const [priority, setPriority] = useState(record.priority)
  const [confirmed, setConfirmed] = useState(false)
  const allowed = statusTransitions[record.status]
  const closing = status === 'closed' && record.status !== 'closed'

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if ((status !== record.status && !allowed.includes(status)) || !Object.hasOwn(priorities, priority)) {
      setError('Choose a permitted status and priority.')
      return
    }
    if (closing && !confirmed) {
      setError('Confirm the closure before saving.')
      return
    }
    const updates = {
      ...(status !== record.status ? { status } : {}),
      ...(priority !== record.priority ? { priority } : {}),
    }
    if (!Object.keys(updates).length) return
    const result = await submit((token, signal) => updateInvestigation(token, record.id, updates, signal),
      'The update could not be confirmed. Refresh the case before retrying.',
      failure => {
        if (!(failure instanceof AuthApiError)) return
        if (failure.status === 403 || failure.status === 404) onStale()
        if (failure.status === 400) return 'This status change is unavailable. Refresh the case to review its current status.'
      })
    if (result) onSaved()
  }

  return (
    <Card className="case-panel">
      <h2>Investigation progress</h2>
      <form className="case-form" aria-busy={busy} onSubmit={event => void save(event)}>
        <div className="investigation-columns">
          <Select label="Investigation status" value={status} disabled={busy || !allowed.length}
            onChange={event => { setStatus(event.target.value as CaseRecord['status']); setConfirmed(false) }}>
            {[record.status, ...allowed].map(value => <option key={value} value={value}>{statuses[value]}</option>)}
          </Select>
          <Select label="Case priority" value={priority} disabled={busy}
            onChange={event => setPriority(event.target.value as CaseRecord['priority'])}>
            {Object.entries(priorities).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
        </div>
        {closing && <label className="investigation-confirm">
          <input type="checkbox" required checked={confirmed} onChange={event => setConfirmed(event.target.checked)} />
          Confirm case closure. Investigator accounts cannot reopen closed cases.
        </label>}
        {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
        <div className="investigation-actions">
          <Button type="submit" disabled={busy || (status === record.status && priority === record.priority)}>
            {busy ? 'Saving…' : 'Save changes'}
          </Button>
          {error && <Button variant="secondary" onClick={onStale}>Refresh case</Button>}
        </div>
      </form>
    </Card>
  )
}

function Activity({ id, revision }: { id: string; revision: number }) {
  const load = useCallback((token: string, signal: AbortSignal) => recentActivity(token, id, signal), [id])
  const { result, reload, retrySession } = useCaseResource(load, revision)
  return (
    <Card className="case-panel">
      <h2>Recent case activity</h2>
      {!result && <LoadingIndicator label="Loading case activity" />}
      {result && ('error' in result
        ? <ErrorState title="Case activity unavailable" description={result.error}
          action={<Button onClick={result.unauthorized ? retrySession : reload}>Retry activity</Button>} />
        : <>
          <p>{result.data.truncated ? 'Only a selection of recent events is shown.' : 'Recent system events for this case.'}</p>
          {result.data.events.length > 0
            ? <ol className="case-activity">{result.data.events.map(event => (
              <li key={`${event.event_type}-${event.reference_id}`}>
                <span>{timelineTitle(event)}</span><time dateTime={event.occurred_at}>{formatCaseDate(event.occurred_at)}</time>
              </li>
            ))}</ol>
            : <p>No activity is recorded.</p>}
        </>)}
    </Card>
  )
}

export function InvestigationDetail({ id }: { id: string }) {
  const load = useCallback((token: string, signal: AbortSignal) => readCase(token, id, signal), [id])
  const { result, reload, retrySession } = useCaseResource(load)
  const [revision, setRevision] = useState(0)
  const [progressSaved, setProgressSaved] = useState(false)
  function refresh() {
    reload()
    setRevision(value => value + 1)
  }

  if (!result) return <LoadingIndicator label="Loading assigned case" />
  if ('error' in result) return <ErrorState title="Case unavailable" description={result.error}
    action={<div className="investigation-actions">
      <Button onClick={result.unauthorized ? retrySession : reload}>{result.unauthorized ? 'Reconnect' : 'Retry'}</Button>
      <Link className="auth-link" to={investigationRoot}>Return to assigned cases</Link>
    </div>} />
  const { record, evidence } = result.data
  return (
    <>
      <Link className="auth-link" to={investigationRoot}>Back to assigned cases</Link>
      <header className="case-heading">
        <div><p>{record.case_number}</p><h1>{record.title}</h1></div>
        <Badge tone={caseStatusTones[record.status]}>{statuses[record.status]}</Badge>
      </header>
      <Card className="case-panel" role="region" aria-label="Complaint details">
        <h2>Complaint details</h2>
        <p className="case-description">{record.description}</p>
        <dl className="case-details">
          <dt>Complainant account ID</dt><dd><Reference value={record.complainant_id} /></dd>
          <dt>Priority</dt><dd><span className="case-priority" data-priority={record.priority}>{priorities[record.priority]}</span></dd>
          <dt>Submitted</dt><dd>{formatCaseDate(record.created_at)}</dd>
          <dt>Last updated</dt><dd>{formatCaseDate(record.updated_at)}</dd>
          {record.incident_date && <><dt>Incident date</dt><dd>{formatCaseDate(record.incident_date)}</dd></>}
          {record.accused_identifier && <><dt>Account or identifier involved</dt><dd>{record.accused_identifier}</dd></>}
          {record.closed_at && <><dt>Closed</dt><dd>{formatCaseDate(record.closed_at)}</dd></>}
        </dl>
      </Card>
      {progressSaved && <p className="auth-notice" role="status">Investigation updated.</p>}
      <ProgressForm key={`${record.status}/${record.priority}`} record={record}
        onSaved={() => { setProgressSaved(true); refresh() }} onStale={() => { setProgressSaved(false); refresh() }} />
      <Activity id={id} revision={revision} />
      <InvestigationEvidence evidence={evidence} onChanged={refresh} />
      <CaseForensics id={id} revision={revision} evidenceCount={evidence.length} />
      {record.status === 'closed'
        ? <p className="auth-notice">This case is closed. Evidence uploads are unavailable.</p>
        : <EvidenceForm id={id} onUploaded={refresh} submissionDetails />}
    </>
  )
}
