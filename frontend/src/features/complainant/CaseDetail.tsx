import { useCallback, useState } from 'react'
import { Clock3 } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { EmptyState, ErrorState, LoadingIndicator } from '../../components/ui/Feedback'
import { Badge, Card } from '../../components/ui/Surfaces'
import { caseRoot, caseStatusTones, formatCaseDate, integrityTones, platforms, priorities, readCase, readCustody, statuses } from './cases-api'
import type { EvidenceRecord } from './cases-api'
import { formatLabel, integrityLabel } from '../labels'
import { EvidenceForm } from './EvidenceForm'
import { useCaseResource } from './useCaseResource'

export function CustodyHistory({ id, detailed = false }: { id: string; detailed?: boolean }) {
  const load = useCallback((token: string, signal: AbortSignal) => readCustody(token, id, signal), [id])
  const { result, reload, retrySession } = useCaseResource(load)
  if (!result) return <LoadingIndicator label="Loading custody history" />
  if ('error' in result) return <ErrorState title="Custody history unavailable" description={result.error}
    action={<Button onClick={result.unauthorized ? retrySession : reload}>Retry</Button>} />
  if (!result.data.length) return <p>No custody entries are recorded.</p>
  const entries = [...result.data].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at))
  return <ol className="forensic-events" aria-label="Chronological custody history">{entries.map(entry => (
    <li key={entry.id}>
      <div className="investigation-actions"><Clock3 size={16} aria-hidden="true" /><strong>{formatLabel(entry.action)}</strong></div>
      <time dateTime={entry.created_at}>{formatCaseDate(entry.created_at)}</time>
      {detailed && <div className="custody-details">
        {entry.description && <details><summary>Recorded description</summary><p>{entry.description}</p></details>}
        {entry.action === 'verified' && entry.description?.includes('FAILED') && <Badge tone="danger">Integrity check failed</Badge>}
        {entry.action === 'verified' && entry.description?.endsWith(' passed') && <Badge tone="success">Integrity check passed</Badge>}
        {entry.performed_by ? <Reference label="Actor account" value={entry.performed_by} /> : <p>Actor information unavailable</p>}
      </div>}
    </li>
  ))}</ol>
}

function EvidenceItem({ evidence }: { evidence: EvidenceRecord }) {
  const [open, setOpen] = useState(false)
  return (
    <li className="evidence-item">
      <div className="case-heading">
        <div>
          <strong>{evidence.original_filename}</strong>
          <p>{evidence.evidence_number} · {platforms[evidence.source_platform]} · {new Intl.NumberFormat().format(evidence.file_size)} bytes</p>
        </div>
        <Badge tone={integrityTones[evidence.integrity_status]}>{integrityLabel(evidence.integrity_status)}</Badge>
      </div>
      <p>Uploaded {formatCaseDate(evidence.created_at)}</p>
      <Button size="small" variant="secondary" aria-expanded={open}
        aria-controls={`custody-${evidence.id}`} onClick={() => setOpen(!open)}>{open ? 'Hide custody history' : 'View custody history'}</Button>
      <div id={`custody-${evidence.id}`} hidden={!open}>{open && <CustodyHistory id={evidence.id} />}</div>
    </li>
  )
}

export function CaseDetail({ id }: { id: string }) {
  const location = useLocation()
  const load = useCallback((token: string, signal: AbortSignal) => readCase(token, id, signal), [id])
  const { result, reload, retrySession } = useCaseResource(load)
  if (!result) return <LoadingIndicator label="Loading case" />
  if ('error' in result) return <ErrorState title="Case unavailable" description={result.error}
    action={result.unauthorized ? <Button onClick={retrySession}>Reconnect</Button> : <Link className="auth-link" to={caseRoot}>Return to my cases</Link>} />
  const { record, evidence } = result.data

  return (
    <>
      <header className="case-heading">
        <div><p>{record.case_number}</p><h1>{record.title}</h1></div>
        <Badge tone={caseStatusTones[record.status]}>{statuses[record.status]}</Badge>
      </header>
      {location.state?.created === true && <p className="auth-notice" role="status">Complaint submitted successfully.</p>}
      <Card className="case-panel">
        <h2>Complaint details</h2>
        <p className="case-description">{record.description}</p>
        <dl className="case-details">
          <dt>Priority</dt><dd><span className="case-priority" data-priority={record.priority}>{priorities[record.priority]}</span></dd>
          {record.incident_date && <><dt>Incident date</dt><dd>{formatCaseDate(record.incident_date)}</dd></>}
          {record.accused_identifier && <><dt>Account or identifier involved</dt><dd>{record.accused_identifier}</dd></>}
        </dl>
      </Card>
      <Card className="case-panel">
        <h2>Case activity</h2>
        <ol className="case-activity">
          <li><span>Complaint submitted</span><time dateTime={record.created_at}>{formatCaseDate(record.created_at)}</time></li>
          {record.updated_at !== record.created_at && <li><span>Last case update</span><time dateTime={record.updated_at}>{formatCaseDate(record.updated_at)}</time></li>}
          {record.closed_at && <li><span>Case closed</span><time dateTime={record.closed_at}>{formatCaseDate(record.closed_at)}</time></li>}
        </ol>
      </Card>
      {record.status === 'closed'
        ? <p className="auth-notice">This case is closed. Evidence uploads are unavailable.</p>
        : <EvidenceForm id={record.id} onUploaded={reload} />}
      <section aria-labelledby="submitted-evidence">
        <h2 id="submitted-evidence">Submitted evidence</h2>
        {evidence.length ? <ul className="evidence-list">{evidence.map(item => <EvidenceItem evidence={item} key={item.id} />)}</ul>
          : <EmptyState title="No evidence submitted" description="Files added to this case will appear here." />}
      </section>
    </>
  )
}
