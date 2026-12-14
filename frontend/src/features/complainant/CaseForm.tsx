import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Input, Textarea } from '../../components/ui/Fields'
import { Card } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import { attachmentError, uploadAttachment } from './attachment-upload'
import { ComplaintAttachments, evidenceFileError } from './ComplaintAttachments'
import type { Attachment } from './ComplaintAttachments'
import { caseRoot, createCase } from './cases-api'
import type { CaseInput, CaseRecord } from './cases-api'
import { useCaseMutation } from './useCaseResource'

export function CaseForm() {
  const navigate = useNavigate()
  const { busy, error, submit } = useCaseMutation()
  const [validation, setValidation] = useState({ title: '', description: '', accused: '', date: '' })
  const [attachments, setAttachments] = useState<Attachment[]>([])
  const [fileProblems, setFileProblems] = useState<string[]>([])
  const [savedCase, setSavedCase] = useState<CaseRecord | null>(null)
  const createdCase = useRef<CaseRecord | null>(null)
  const nextId = useRef(0)

  function addFiles(files: File[]) {
    const problems: string[] = []
    const accepted: Attachment[] = []
    for (const file of files) {
      const problem = evidenceFileError(file)
      if (problem) problems.push(`${file.name}: ${problem}`)
      else accepted.push({ id: nextId.current++, file, platform: 'other', status: 'pending' })
    }
    setAttachments(current => [...current, ...accepted])
    setFileProblems(problems)
  }

  function updateAttachment(id: number, changes: Partial<Attachment>) {
    setAttachments(current => current.map(file => file.id === id ? { ...file, ...changes } : file))
  }

  async function saveAndUpload(input?: CaseInput) {
    const remaining = attachments.filter(file => file.status === 'pending' || file.status === 'failed')
    const completed = await submit(async (token, signal) => {
      let record = createdCase.current
      if (!record) {
        if (!input) return null
        record = await createCase(token, input, signal)
        signal.throwIfAborted()
        createdCase.current = record
        setSavedCase(record)
      }
      let failed = false
      for (const attachment of remaining) {
        signal.throwIfAborted()
        const data = new FormData()
        data.set('file', attachment.file)
        data.set('source_platform', attachment.platform)
        updateAttachment(attachment.id, { status: 'uploading', error: undefined, percent: undefined })
        try {
          const status = await uploadAttachment(token, record.id, data, signal,
            percent => updateAttachment(attachment.id, { percent }))
          signal.throwIfAborted()
          updateAttachment(attachment.id, { status })
        } catch (failure) {
          signal.throwIfAborted()
          failed = true
          updateAttachment(attachment.id, { status: 'failed', error: attachmentError(failure) })
          if (failure instanceof AuthApiError && (failure.status === 401 || failure.status === 429)) break
        }
      }
      return failed ? null : record
    }, 'The complaint could not be confirmed. Check My cases before submitting again.')
    if (completed) void navigate(`${caseRoot}/${completed.id}`, { replace: true, state: { created: true } })
  }

  async function submitComplaint(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (createdCase.current) {
      await saveAndUpload()
      return
    }
    const form = event.currentTarget
    const values = new FormData(form)
    const title = String(values.get('title') ?? '').trim()
    const description = String(values.get('description') ?? '').trim()
    const accused = String(values.get('accused_identifier') ?? '').trim()
    const date = String(values.get('incident_date') ?? '')
    const incident = date ? new Date(date) : null
    const titleLength = [...title].length
    const descriptionLength = [...description].length
    const errors = {
      title: titleLength < 5 || titleLength > 200 ? 'Enter a title between 5 and 200 characters.' : '',
      description: descriptionLength < 10 || descriptionLength > 5000 ? 'Enter a description between 10 and 5,000 characters.' : '',
      accused: [...accused].length > 255 ? 'Enter an account or identifier of up to 255 characters.' : '',
      date: incident && Number.isNaN(incident.getTime()) ? 'Enter a valid incident date and time.' : '',
    }
    setValidation(errors)
    const firstError = [
      ['title', errors.title], ['description', errors.description],
      ['accused_identifier', errors.accused], ['incident_date', errors.date],
    ].find(([, error]) => error)
    if (firstError) {
      requestAnimationFrame(() => (form.elements.namedItem(firstError[0]) as HTMLElement | null)?.focus())
      return
    }
    await saveAndUpload({
      title, description, accused_identifier: accused || null, incident_date: incident?.toISOString() ?? null,
    })
  }

  return (
    <>
      <header className="case-heading"><div><h1>Submit a complaint</h1><p>Tell us what happened and attach any relevant evidence.</p></div></header>
      <Card className="case-panel">
        <form className="case-form" noValidate aria-busy={busy} onSubmit={event => void submitComplaint(event)}>
          {savedCase && <p className="auth-notice" data-tone="success" role="status">
            Complaint {savedCase.case_number} saved. {busy ? 'Uploading evidence…' : 'You can retry the remaining files or open your saved case.'}
          </p>}
          <fieldset className="case-form complaint-fields" disabled={busy || Boolean(savedCase)}>
            <legend className="sr-only">Complaint details</legend>
            <Input label="Complaint title" name="title" required error={validation.title} />
            <Textarea label="Description" name="description" description="Describe what happened, where it happened, and how often." required error={validation.description} />
            <Input label="Account or identifier involved (optional)" name="accused_identifier" error={validation.accused} />
            <Input label="Incident date and time (optional)" name="incident_date" type="datetime-local" description="Use your local time. Leave this blank if you are unsure." error={validation.date} />
          </fieldset>
          <ComplaintAttachments files={attachments} busy={busy} saved={Boolean(savedCase)} problems={fileProblems}
            onAdd={addFiles} onPlatform={(id, platform) => updateAttachment(id, { platform })}
            onRemove={id => setAttachments(current => current.filter(file => file.id !== id))} />
          {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
          <div className="case-actions">
            <Button type="submit" disabled={busy || Boolean(savedCase && attachments.every(file =>
              file.status === 'uploaded' || file.status === 'already-uploaded'))}>
              {savedCase ? busy ? 'Uploading evidence…' : 'Upload remaining files' : busy ? 'Submitting…' : 'Submit complaint'}
            </Button>
            {!busy && (savedCase
              ? <Link className="auth-link" to={`${caseRoot}/${savedCase.id}`}>Open saved case</Link>
              : <Link className="auth-link" to={caseRoot}>Cancel</Link>)}
          </div>
        </form>
      </Card>
    </>
  )
}
