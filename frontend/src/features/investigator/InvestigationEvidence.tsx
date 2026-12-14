import { useCallback, useState } from 'react'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Badge, Card } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { CustodyHistory } from '../complainant/CaseDetail'
import { downloadEvidence, formatCaseDate, integrityTones, platforms } from '../complainant/cases-api'
import type { EvidenceRecord } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { EvidenceAnalysis } from '../forensics/EvidenceAnalysis'
import { ForensicDisclosure, ForensicResult, HashValue, ProofResult } from '../forensics/ForensicControls'
import { saveAttachment } from '../forensics/forensic-download'
import { integrityLabel } from '../labels'
import { formatLabel, readEvidenceProof } from '../forensics/forensics-api'
import { verifyEvidence } from './investigation-api'

function EvidenceProof({ id, revision }: { id: string; revision: number }) {
  const load = useCallback((token: string, signal: AbortSignal) => readEvidenceProof(token, id, signal), [id])
  const resource = useCaseResource(load, revision)
  return <ForensicResult resource={resource} label="local ledger proof">{proof => <ProofResult proof={proof} />}</ForensicResult>
}

function InvestigationFile({ file, onChanged }: { file: EvidenceRecord; onChanged: () => void }) {
  const { busy, error, submit } = useCaseMutation()
  const [verification, setVerification] = useState<Awaited<ReturnType<typeof verifyEvidence>>>()
  const [message, setMessage] = useState('')
  const [showCustody, setShowCustody] = useState(false)
  const [custodyVersion, setCustodyVersion] = useState(0)
  const currentStatus = verification?.integrity_status ?? file.integrity_status

  function refreshLogs() {
    setCustodyVersion(version => version + 1)
    onChanged()
  }

  async function verify() {
    setMessage('')
    setVerification(undefined)
    const result = await submit((token, signal) => verifyEvidence(token, file.id, signal),
      'Verification could not be confirmed. Review custody history before retrying.')
    if (!result) return
    setVerification(result)
    refreshLogs()
  }

  async function download() {
    setMessage('')
    const bytes = await submit((token, signal) => downloadEvidence(token, file.id, signal),
      'The download could not be completed.',
      failure => {
        if (!(failure instanceof AuthApiError) || failure.status !== 409) return
        setVerification(undefined)
        refreshLogs()
        return 'The server blocked this download because the integrity check failed.'
      })
    if (!bytes) return
    saveAttachment(bytes, file.original_filename)
    setMessage('Evidence download started.')
    refreshLogs()
  }

  return (
    <li className="evidence-item">
      <div className="case-heading">
        <div><strong>{file.original_filename}</strong>
          <p>{file.evidence_number} · {platforms[file.source_platform]} · {new Intl.NumberFormat().format(file.file_size)} bytes</p>
        </div>
        <Badge tone={integrityTones[currentStatus]}>{integrityLabel(currentStatus)}</Badge>
      </div>
      <p>Uploaded {formatCaseDate(file.created_at)}</p>
      <details className="investigation-file-details">
        <summary>Evidence metadata</summary>
        <dl className="case-details">
          <dt>Evidence type</dt><dd>{formatLabel(file.evidence_type)}</dd>
          <dt>Content type</dt><dd>{file.mime_type}</dd>
          <dt>Processing status</dt><dd>{formatLabel(file.status)}</dd>
          <dt>Uploaded by (account ID)</dt><dd><Reference value={file.uploaded_by} /></dd>
          <dt>Encrypted at rest</dt><dd>{file.is_encrypted ? 'Yes' : 'No'}</dd>
          <dt>Recorded SHA-256</dt><dd><HashValue value={file.sha256_hash} /></dd>
          <dt>Last verified</dt><dd>{file.last_verified_at ? formatCaseDate(file.last_verified_at) : 'No recorded check'}</dd>
          {file.sender_identifier && <><dt>Sender identifier</dt><dd>{file.sender_identifier}</dd></>}
          {file.original_timestamp && <><dt>Original timestamp</dt><dd>{formatCaseDate(file.original_timestamp)}</dd></>}
          {file.description && <><dt>Description</dt><dd className="case-description">{file.description}</dd></>}
        </dl>
      </details>
      <div className="investigation-actions" aria-busy={busy}>
        <Button variant="secondary" size="small" disabled={busy || currentStatus === 'tampered'}
          onClick={() => void download()}>Download original</Button>
        <Button variant="secondary" size="small" disabled={busy} onClick={() => void verify()}>Verify integrity</Button>
        <Button variant="secondary" size="small" aria-expanded={showCustody} aria-controls={`investigator-custody-${file.id}`}
          onClick={() => setShowCustody(open => !open)}>{showCustody ? 'Hide custody history' : 'View custody history'}</Button>
      </div>
      {busy && <p role="status">Processing evidence request…</p>}
      {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
      {message && <p className="auth-notice" role="status">{message}</p>}
      {verification && <div className="auth-notice" data-tone={verification.matches ? undefined : 'error'} role="status">
        <strong>{verification.matches ? 'Integrity verified. The hashes match.' : 'Integrity check failed.'}</strong>
        {verification.reason && <p>{verification.reason}</p>}
        {verification.computed_hash && <div>Computed SHA-256<HashValue value={verification.computed_hash} /></div>}
        {verification.verified_at && <p>{formatCaseDate(verification.verified_at)}</p>}
      </div>}
      <div id={`investigator-custody-${file.id}`} hidden={!showCustody}>
        {showCustody && <CustodyHistory key={custodyVersion} id={file.id} detailed />}
      </div>
      <ForensicDisclosure title="Check local ledger"><EvidenceProof id={file.id} revision={custodyVersion} /></ForensicDisclosure>
      <ForensicDisclosure title="Analysis and review"><EvidenceAnalysis file={file} onChanged={refreshLogs} /></ForensicDisclosure>
    </li>
  )
}

export function InvestigationEvidence({ evidence, onChanged }: { evidence: EvidenceRecord[]; onChanged: () => void }) {
  const [search, setSearch] = useState('')
  const [integrity, setIntegrity] = useState('')
  const [sort, setSort] = useState('newest')
  const term = search.trim().toLowerCase()
  const files = evidence.filter(file => (!integrity || file.integrity_status === integrity)
    && [file.original_filename, file.evidence_number, file.evidence_type, formatLabel(file.evidence_type), file.sha256_hash].some(value => value.toLowerCase().includes(term)))
  files.sort((a, b) => sort === 'filename' ? a.original_filename.localeCompare(b.original_filename)
    : (Date.parse(b.created_at) - Date.parse(a.created_at)) * (sort === 'oldest' ? -1 : 1))
  return (
    <Card className="case-panel">
      <div className="case-heading">
        <h2>Case evidence</h2><Badge>{evidence.length} {evidence.length === 1 ? 'file' : 'files'}</Badge>
      </div>
      {evidence.length > 0 && <div className="case-filters">
        <Input label="Search evidence" type="search" value={search} onChange={event => setSearch(event.target.value)} />
        <Select label="Evidence integrity" value={integrity} onChange={event => setIntegrity(event.target.value)}>
          <option value="">All integrity states</option>
          {['unverified', 'verified', 'tampered'].map(value => <option key={value} value={value}>{integrityLabel(value)}</option>)}
        </Select>
        <Select label="Sort evidence" value={sort} onChange={event => setSort(event.target.value)}>
          <option value="newest">Newest first</option><option value="oldest">Oldest first</option><option value="filename">Filename A–Z</option>
        </Select>
      </div>}
      {files.length
        ? <ul className="evidence-list">{files.map(file => <InvestigationFile key={file.id} file={file} onChanged={onChanged} />)}</ul>
        : <EmptyState title={evidence.length ? 'No matching evidence' : 'No evidence submitted'}
          description={evidence.length ? 'Try a different search or integrity filter.' : 'Files added to this case will appear here.'} />}
    </Card>
  )
}
