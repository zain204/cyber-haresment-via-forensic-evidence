import { useCallback, useState } from 'react'
import type { FormEvent } from 'react'
import { Clock3 } from 'lucide-react'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { Input, Select, Textarea } from '../../components/ui/Fields'
import { Badge, Card } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { formatCaseDate } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { timelineTitle } from '../labels'
import { downloadReport, formatLabel, generateReport, readReportProof, readReports, readTimeline, timelineBatchSize } from './forensics-api'
import type { IntegrityProof, Report } from './forensics-api'
import { ForensicDisclosure, ForensicResult, HashValue, ProofResult } from './ForensicControls'
import { saveAttachment } from './forensic-download'

function Timeline({ id, revision }: { id: string; revision: number }) {
  const [includeMessages, setIncludeMessages] = useState(false)
  const [eventType, setEventType] = useState('')
  const [ascending, setAscending] = useState(false)
  const [page, setPage] = useState(0)
  const [batch, setBatch] = useState(0)
  const load = useCallback((token: string, signal: AbortSignal) => readTimeline(token, id, includeMessages, batch, ascending, signal), [id, includeMessages, batch, ascending])
  const resource = useCaseResource(load, revision)
  function openBatch(value: number) { setBatch(value); setPage(0); setEventType('') }
  return <section className="case-form" aria-label="Investigation timeline">
    <p>This timeline excludes changes to case status and priority.</p>
    <label className="investigation-confirm"><input type="checkbox" checked={includeMessages}
      onChange={event => { setIncludeMessages(event.target.checked); openBatch(0) }} /> Include dated evidence messages</label>
    <ForensicResult resource={resource} label="investigation timeline">{data => {
      const types = [...new Set(data.events.map(event => event.event_type))]
      const events = data.events.filter(event => !eventType || event.event_type === eventType)
      if (!ascending) events.reverse()
      const current = Math.min(page, Math.max(0, Math.ceil(events.length / 12) - 1))
      return <>
        <div className="investigation-columns">
          <Select label="Event type" value={eventType} onChange={event => { setEventType(event.target.value); setPage(0) }}>
            <option value="">All event types</option>{types.map(type => <option key={type} value={type}>{formatLabel(type)}</option>)}
          </Select>
          <Select label="Timeline order" value={ascending ? 'asc' : 'desc'} onChange={event => { setAscending(event.target.value === 'asc'); openBatch(0) }}>
            <option value="desc">Newest first</option><option value="asc">Oldest first</option>
          </Select>
        </div>
        {data.truncated && <p>Some sources reached the event limit. This timeline may be incomplete.</p>}
        {(batch > 0 || data.total_events > timelineBatchSize) && <nav className="case-pagination" aria-label="Timeline record batches">
          <Button variant="secondary" disabled={!batch} onClick={() => openBatch(batch - 1)}>Previous batch</Button>
          <span>Batch {batch + 1} · event filters apply to this batch</span>
          <Button variant="secondary" disabled={(batch + 1) * timelineBatchSize >= data.total_events}
            onClick={() => openBatch(batch + 1)}>Next batch</Button>
        </nav>}
        {includeMessages && data.undated_message_count > 0 && <p>{data.undated_message_count} messages have no timeline timestamp.</p>}
        {events.length ? <ol className="forensic-events" aria-label="Recorded timeline events">
          {events.slice(current * 12, (current + 1) * 12).map((event, index) => (
            <li key={`${event.event_type}-${event.reference_id}-${index}`}>
              <div className="investigation-actions"><Clock3 size={16} aria-hidden="true" /><strong>{timelineTitle(event)}</strong>
                <Badge>{event.time_source === 'content' ? 'Evidence timestamp' : 'System timestamp'}</Badge>
                {(event.event_type === 'review' || event.event_type === 'analysis') && <Badge>{event.event_type === 'review' ? 'Human review' : 'Automated result'}</Badge>}</div>
              <time dateTime={event.occurred_at}>{formatCaseDate(event.occurred_at)}</time>
              {event.description && (['custody', 'investigator_assigned'].includes(event.event_type)
                ? <details><summary>{event.description.endsWith(' (later removed)') ? 'Assignment later removed' : 'Recorded details'}</summary>
                    <p className="case-description">{event.description}</p></details>
                : <p className="case-description">{event.description}</p>)}
              {event.actor_id && <Reference label="Actor account" value={event.actor_id} />}
              {event.evidence_number && <p>Evidence {event.evidence_number}</p>}
            </li>
          ))}
        </ol> : <p>No matching timeline events.</p>}
        {events.length > 12 && <nav className="case-pagination" aria-label="Timeline pagination">
          <Button variant="secondary" disabled={current === 0} onClick={() => setPage(current - 1)}>Previous events</Button>
          <span role="status">{current * 12 + 1}–{Math.min((current + 1) * 12, events.length)} of {events.length}</span>
          <Button variant="secondary" disabled={(current + 1) * 12 >= events.length} onClick={() => setPage(current + 1)}>Next events</Button>
        </nav>}
      </>
    }}</ForensicResult>
  </section>
}

function ReportItem({ report }: { report: Report }) {
  const [proof, setProof] = useState<IntegrityProof>()
  const [message, setMessage] = useState('')
  const { busy, error, submit } = useCaseMutation()
  async function verify() {
    setProof(undefined)
    setMessage('')
    const checked = await submit((token, signal) => readReportProof(token, report.id, signal), 'Report verification could not be completed.')
    if (checked) setProof(checked)
  }
  async function download() {
    setMessage('')
    const file = await submit((token, signal) => downloadReport(token, report.id, signal), 'Report download could not be completed.',
      failure => failure instanceof AuthApiError && failure.status === 409 ? 'The server rejected the download after checking report integrity.' : undefined)
    if (file) { saveAttachment(file, `${report.report_number}.pdf`); setMessage('Report download started.') }
  }
  return <Card className="case-panel">
    <div className="case-heading"><div><h3>{report.title}</h3><p>{report.report_number}</p></div><Badge tone={report.status === 'final' ? 'success' : 'neutral'}>{formatLabel(report.status)}</Badge></div>
    <dl className="case-details">
      <dt>Generated</dt><dd>{formatCaseDate(report.created_at)}</dd>
      <dt>Creator account</dt><dd><Reference value={report.generated_by} /></dd>
      {report.file_sha256 && <><dt>Report SHA-256</dt><dd><HashValue value={report.file_sha256} /></dd></>}
    </dl>
    {report.summary && <p className="case-description">{report.summary}</p>}
    <div className="investigation-actions" aria-busy={busy}>
      <Button size="small" variant="secondary" disabled={busy} onClick={() => void verify()}>Verify report</Button>
      <Button size="small" variant="secondary" disabled={busy || proof?.verdict === 'tampered'} onClick={() => void download()}>Download report PDF</Button>
    </div>
    {busy && <p role="status">Checking report…</p>}
    {error && <p role="alert" className="auth-notice" data-tone="error">{error}</p>}
    {message && <p role="status" className="auth-notice" data-tone="success">{message}</p>}
    {proof && <ProofResult proof={proof} />}
  </Card>
}

function Reports({ id, evidenceCount, onGenerated }: { id: string; evidenceCount: number; onGenerated: () => void }) {
  const load = useCallback((token: string, signal: AbortSignal) => readReports(token, id, signal), [id])
  const resource = useCaseResource(load)
  const { busy, error, setError, submit } = useCaseMutation()
  const [notice, setNotice] = useState('')
  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const details = new FormData(form)
    const title = String(details.get('title') ?? '').trim()
    const summary = String(details.get('summary') ?? '').trim()
    setNotice('')
    if (title && [...title].length < 5) return setError('Enter at least five characters for a custom title.')
    const report = await submit((token, signal) => generateReport(token, id, {
      title: title || null, summary: summary || null, include_messages: details.has('include_messages'),
    }, signal), 'Report generation could not be confirmed. Check the report list before retrying.',
    failure => failure instanceof AuthApiError && failure.status === 409 ? 'Add evidence before generating a report.' : undefined)
    if (report) { form.reset(); setNotice('Forensic report generated.'); resource.reload(); onGenerated() }
  }
  return <section className="case-form" aria-label="Case reports">
    <p>Generated reports summarize the case records available at generation time.</p>
    {evidenceCount > 0 && evidenceCount <= 50 ? <form className="case-form" onSubmit={event => void generate(event)} aria-busy={busy}>
      <Input label="Report title (optional)" name="title" maxLength={200} />
      <Textarea label="Report summary (optional)" name="summary" maxLength={5000} />
      <label className="investigation-confirm"><input type="checkbox" name="include_messages" /> Include parsed message excerpts</label>
      {error && <p role="alert" className="auth-notice" data-tone="error">{error}</p>}
      {notice && <p role="status" className="auth-notice" data-tone="success">{notice}</p>}
      <div><Button type="submit" disabled={busy}>{busy ? 'Generating report…' : 'Generate forensic report'}</Button></div>
    </form> : <p>{evidenceCount ? 'Reports are available for cases with up to 50 evidence items.' : 'A report requires submitted case evidence.'}</p>}
    <ForensicResult resource={resource} label="case reports">{reports => reports.length
      ? reports.map(report => <ReportItem key={report.id} report={report} />)
      : <p>No reports have been generated for this case.</p>}</ForensicResult>
  </section>
}

export function CaseForensics({ id, revision, evidenceCount }: { id: string; revision: number; evidenceCount: number }) {
  const [reportGeneration, setReportGeneration] = useState(0)
  return <Card className="case-panel">
    <h2>Forensic investigation</h2>
    <ForensicDisclosure title="Investigation timeline"><Timeline id={id} revision={revision + reportGeneration} /></ForensicDisclosure>
    <ForensicDisclosure title="Forensic reports"><Reports id={id} evidenceCount={evidenceCount}
      onGenerated={() => setReportGeneration(value => value + 1)} /></ForensicDisclosure>
  </Card>
}
