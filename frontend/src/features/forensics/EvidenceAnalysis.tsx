import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { Select, Textarea } from '../../components/ui/Fields'
import { Dialog } from '../../components/ui/Overlays'
import { Badge, Card } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { formatCaseDate } from '../complainant/cases-api'
import type { EvidenceRecord } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { ForensicDisclosure, ForensicResult } from './ForensicControls'
import { categories, formatLabel, parseEvidence, readAnalysis, readMessages, runAnalysis, severities, submitReview } from './forensics-api'
import type { Analysis, Decision, ReviewInput } from './forensics-api'

const percentage = new Intl.NumberFormat(undefined, { style: 'percent', maximumFractionDigits: 1 })

function ReviewForm({ id, onSaved }: { id: string; onSaved: () => void }) {
  const [open, setOpen] = useState(false)
  const [decision, setDecision] = useState<Decision>('confirmed')
  const { busy, error, setError, submit } = useCaseMutation()
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const category = (fields.get('category') || null) as ReviewInput['final_category']
    const severity = (fields.get('severity') || null) as ReviewInput['final_severity']
    const comments = String(fields.get('comments') ?? '').trim()
    if ((category && !categories.includes(category)) || (severity && !severities.includes(severity))) {
      return setError('Choose a valid category and severity.')
    }
    if (decision === 'modified' && !category && !severity) return setError('Choose an amended category or severity.')
    if (decision === 'rejected' && [...comments].length < 5) return setError('Explain the rejection in at least five characters.')
    const result = await submit((token, signal) => submitReview(token, id, {
      decision, comments: comments || null, final_category: category, final_severity: severity,
    }, signal), 'Review submission could not be confirmed. Check the history before retrying.')
    if (result) { setOpen(false); onSaved() }
  }
  return <Dialog title="Review analysis" description="This records a human assessment of the stored automated result."
    trigger={<Button size="small" variant="secondary">Review analysis</Button>} open={open} onOpenChange={value => {
      if (!busy) { setOpen(value); setError(''); setDecision('confirmed') }
    }}>
    <form className="case-form" aria-busy={busy} onSubmit={event => void save(event)}>
      <Select label="Review decision" value={decision} onChange={event => setDecision(event.target.value as Decision)}>
        <option value="confirmed">Confirm result</option><option value="modified">Modify result</option><option value="rejected">Reject result</option>
      </Select>
      {decision === 'modified' && <>
        <Select label="Final category" name="category" defaultValue=""><option value="">Keep original</option>
          {categories.map(value => <option key={value} value={value}>{formatLabel(value)}</option>)}</Select>
        <Select label="Final severity" name="severity" defaultValue=""><option value="">Keep original</option>
          {severities.map(value => <option key={value} value={value}>{formatLabel(value)}</option>)}</Select>
      </>}
      <Textarea label="Review comments" name="comments" maxLength={2000} required={decision === 'rejected'} />
      {error && <p role="alert" className="auth-notice" data-tone="error">{error}</p>}
      <div><Button type="submit" disabled={busy}>{busy ? 'Saving review…' : 'Save review'}</Button></div>
    </form>
  </Dialog>
}

function AnalysisResult({ result, onChanged }: { result: Analysis; onChanged: () => void }) {
  return <Card className="case-panel">
    <div className="case-heading"><h3>Stored automated result</h3><Badge>{formatLabel(result.review_status)}</Badge></div>
    <p>Automated classification is an assessment aid and requires human evaluation.</p>
    <dl className="case-details">
      <dt>Recorded</dt><dd>{formatCaseDate(result.created_at)}</dd>
      <dt>Source</dt><dd>{result.details?.source === 'image' ? 'Image OCR' : result.details?.source === 'text' ? 'Parsed message text' : 'Unavailable'}</dd>
      <dt>Model version</dt><dd>{result.model_version}</dd>
      <dt>Language</dt><dd>{formatLabel(result.language)}</dd>
      <dt>Model category</dt><dd>{formatLabel(result.category)}</dd>
      <dt>Model severity</dt><dd>{formatLabel(result.severity)}</dd>
      <dt>Model confidence</dt><dd>{percentage.format(result.confidence)}</dd>
      {result.details?.characters_analyzed != null && <><dt>Characters assessed</dt><dd>{result.details.characters_analyzed}</dd></>}
      {result.details?.messages_analyzed != null && <><dt>Messages assessed</dt><dd>{result.details.messages_analyzed}</dd></>}
      {result.details?.ocr_model_version && <><dt>OCR model</dt><dd>{result.details.ocr_model_version}</dd></>}
      {result.details?.ocr_confidence != null && <><dt>OCR confidence</dt><dd>{percentage.format(result.details.ocr_confidence)}</dd></>}
      {result.review_status !== 'pending' && <>
        <dt>Reviewed category</dt><dd>{result.effective_category ? formatLabel(result.effective_category) : 'Discarded'}</dd>
        <dt>Reviewed severity</dt><dd>{result.effective_severity ? formatLabel(result.effective_severity) : 'Discarded'}</dd>
      </>}
    </dl>
    {result.details?.truncated && <p>Only part of the extracted text was analyzed.</p>}
    {result.details?.scores && <details><summary>Model-provided scores</summary>
      <dl className="case-details">{Object.entries(result.details.scores).map(([label, value]) => (
        <div key={label} className="investigation-stat"><dt>{formatLabel(label)}</dt><dd>{value}</dd></div>
      ))}</dl>
    </details>}
    {result.ocr_text && <details><summary>Stored OCR text</summary><p className="case-description">{result.ocr_text}</p></details>}
    <ReviewForm id={result.id} onSaved={onChanged} />
    {result.reviews.length > 0 && <ol className="forensic-events" aria-label="Review history">{result.reviews.map(review => (
      <li key={review.id}>
        <strong>{formatLabel(review.decision)}</strong><time dateTime={review.created_at}>{formatCaseDate(review.created_at)}</time>
        <Reference label="Reviewer account" value={review.reviewer_id} />
        {(review.final_category || review.final_severity) && <p>{[review.final_category, review.final_severity].flatMap(value => value ? [formatLabel(value)] : []).join(' · ')}</p>}
        {review.comments && <p className="case-description">{review.comments}</p>}
      </li>
    ))}</ol>}
  </Card>
}

function Messages({ id }: { id: string }) {
  const [page, setPage] = useState(0)
  const load = useCallback((token: string, signal: AbortSignal) => readMessages(token, id, page * 20, signal), [id, page])
  const resource = useCaseResource(load)
  return <ForensicResult resource={resource} label="parsed messages">{messages => <>
    {messages.length ? <ol className="forensic-events">{messages.map(message => <li key={message.id}>
      <strong>{message.sender ?? 'Unknown sender'}</strong>
      {message.sent_at && <time dateTime={message.sent_at}>{formatCaseDate(message.sent_at)}</time>}
      <p>{formatLabel(message.extraction_method)}</p><p className="case-description">{message.message_text}</p>
    </li>)}</ol> : <p>No parsed messages on this page.</p>}
    <nav className="case-pagination" aria-label="Parsed message pagination">
      <Button size="small" variant="secondary" disabled={!page} onClick={() => setPage(value => value - 1)}>Previous messages</Button>
      <Button size="small" variant="secondary" disabled={messages.length < 20} onClick={() => setPage(value => value + 1)}>Next messages</Button>
    </nav>
  </>}</ForensicResult>
}

export function EvidenceAnalysis({ file, onChanged }: { file: EvidenceRecord; onChanged: () => void }) {
  const load = useCallback((token: string, signal: AbortSignal) => readAnalysis(token, file.id, signal), [file.id])
  const resource = useCaseResource(load)
  const { busy, error, submit } = useCaseMutation()
  const [notice, setNotice] = useState('')
  const [revision, setRevision] = useState(0)
  const textSource = file.evidence_type === 'email' || file.evidence_type === 'chat_export'
  const supported = textSource || file.evidence_type === 'screenshot'

  function refresh() { resource.reload(); onChanged() }
  async function parse() {
    setNotice('')
    const result = await submit((token, signal) => parseEvidence(token, file.id, signal), 'Parsing could not be confirmed. Check the evidence record before retrying.')
    if (result) {
      setNotice(`Extracted ${result.message_count} messages and ${result.entity_count} entities. ${result.warnings.join(' ')}`.trim())
      setRevision(value => value + 1)
      onChanged()
    }
  }
  async function analyze() {
    setNotice('')
    const result = await submit((token, signal) => runAnalysis(token, file.id, signal),
      'Analysis could not be confirmed. Check stored results before retrying.', failure => {
        if (!(failure instanceof AuthApiError)) return
        if (failure.status === 503 || failure.status === 502) return 'OCR or classification service unavailable. No new analysis result was confirmed.'
        if (failure.status === 422) return 'No readable text was found for analysis.'
        if (failure.status === 409) return 'Analysis was blocked. Check evidence parsing and integrity.'
      })
    if (result) { setNotice('Analysis result stored.'); refresh() }
  }

  return <section className="case-form" aria-label="Forensic analysis">
    <h3>Evidence analysis</h3>
    <p className="auth-notice">Text recognition and classification require a separate service, which is unavailable in the bundled preview. You can still review stored results.</p>
    <div className="investigation-actions" aria-busy={busy}>
      {supported && <Button size="small" variant="secondary" disabled={busy || file.integrity_status === 'tampered'}
        onClick={() => void parse()}>{file.parsed_metadata ? 'Parse again' : 'Parse evidence'}</Button>}
      {supported && <Button size="small" variant="secondary"
        disabled={busy || file.integrity_status === 'tampered' || (textSource && !file.parsed_metadata)}
        onClick={() => void analyze()}>Request analysis</Button>}
    </div>
    {!supported && <p>Parsing and automated analysis are unavailable for this evidence type.</p>}
    {textSource && !file.parsed_metadata && <p>Parse this evidence before requesting analysis.</p>}
    {busy && <p role="status">Waiting for the forensic service…</p>}
    {error && <p role="alert" className="auth-notice" data-tone="error">{error}</p>}
    {notice && <p role="status" className="auth-notice">{notice}</p>}
    {textSource && file.parsed_metadata && <ForensicDisclosure title="Parsed text"><Messages key={revision} id={file.id} /></ForensicDisclosure>}
    <ForensicResult resource={resource} label="stored analysis">{results => results.length
      ? results.map(result => <AnalysisResult key={result.id} result={result} onChanged={refresh} />)
      : <p>No stored analysis results.</p>}</ForensicResult>
  </section>
}
