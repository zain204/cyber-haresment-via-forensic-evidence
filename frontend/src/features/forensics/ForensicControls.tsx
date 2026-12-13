import { useId, useState } from 'react'
import type { ReactNode } from 'react'
import { Button } from '../../components/ui/Button'
import { ErrorState, LoadingIndicator } from '../../components/ui/Feedback'
import { formatCaseDate } from '../complainant/cases-api'
import { formatLabel } from './forensics-api'
import type { IntegrityProof } from './forensics-api'

export function ForensicResult<T>({ resource, label, children }: {
  resource: { result?: { data: T } | { error: string; unauthorized: boolean }; reload: () => void; retrySession: () => void }
  label: string
  children: (data: T) => ReactNode
}) {
  const { result, reload, retrySession } = resource
  if (!result) return <LoadingIndicator label={`Loading ${label}`} />
  if ('error' in result) return <ErrorState title={`Could not load ${label}`} description={result.error}
    action={<Button variant="secondary" onClick={result.unauthorized ? retrySession : reload}>Retry</Button>} />
  return children(result.data)
}

export function ForensicDisclosure({ title, children }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  return <div className="forensic-disclosure">
    <Button size="small" variant="secondary" aria-expanded={open} aria-controls={id} onClick={() => setOpen(value => !value)}>{title}</Button>
    <div id={id} hidden={!open}>{open && children}</div>
  </div>
}

export function HashValue({ value }: { value: string }) {
  const [notice, setNotice] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setNotice('SHA-256 copied.')
    } catch {
      setNotice('Clipboard unavailable. Select the hash to copy it.')
    }
  }
  return <div className="forensic-hash"><code>{value}</code>
    <Button size="small" variant="secondary" onClick={() => void copy()}>Copy SHA-256</Button>
    {notice && <span role="status">{notice}</span>}
  </div>
}

export function ProofResult({ proof }: { proof: IntegrityProof }) {
  const labels = {
    authentic: 'File and local ledger checks passed',
    tampered: 'Integrity check failed',
    ledger_compromised: 'Local ledger check failed',
    not_anchored: 'No local ledger anchor found',
  }
  return <div className="auth-notice" role="status" data-tone={proof.verdict === 'authentic' ? undefined : 'error'}>
    <strong>{labels[proof.verdict]}</strong>
    <dl className="case-details">
      <dt>File hash</dt><dd>{proof.file_matches_database ? 'Matches database' : 'Could not be matched'}</dd>
      <dt>Local ledger anchor</dt><dd>{!proof.ledger_record_found ? 'Unavailable' : proof.ledger_matches_file ? 'Matches file' : 'Could not be matched'}</dd>
      <dt>Local ledger chain</dt><dd>{proof.chain.valid ? 'Valid' : 'Invalid'} · {proof.chain.verified_records} of {proof.chain.total_records} records checked</dd>
      <dt>Checked</dt><dd>{formatCaseDate(proof.checked_at)}</dd>
    </dl>
    {proof.file_reason && <p>{proof.file_reason}</p>}
    {proof.chain.reason && <p>{proof.chain.reason}</p>}
    {!!proof.ledger_records?.length && <details><summary>Recorded ledger events</summary>
      <ol className="forensic-events">{proof.ledger_records.map(record => <li key={record.id}>
        <strong>{formatLabel(record.event_type)}</strong><time dateTime={record.created_at}>{formatCaseDate(record.created_at)}</time>
        <p>Ledger type {formatLabel(record.ledger_type)}</p>
      </li>)}</ol>
    </details>}
  </div>
}
