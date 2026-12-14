import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../components/ui/Button'
import { Card } from '../../components/ui/Surfaces'
import { Input, Select, Textarea } from '../../components/ui/Fields'
import { evidenceAccept, maxEvidenceBytes, platforms, submitEvidence } from './cases-api'
import { useCaseMutation } from './useCaseResource'

export function EvidenceForm({ id, onUploaded, submissionDetails = false }: {
  id: string
  onUploaded: () => void
  submissionDetails?: boolean
}) {
  const { busy, error, setError, submit } = useCaseMutation()
  const [uploaded, setUploaded] = useState(false)
  const [fileError, setFileError] = useState('')

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    const file = data.get('file')
    const extension = file instanceof File ? file.name.toLowerCase().match(/\.[^.]+$/)?.[0] : undefined
    setUploaded(false)
    setError('')
    let problem = ''
    if (!(file instanceof File) || !file.size) problem = 'Choose a non-empty evidence file.'
    else if (!extension || !evidenceAccept.split(',').includes(extension)) problem = 'Choose a supported screenshot, email, chat export, or PDF.'
    else if (file.size > maxEvidenceBytes) problem = 'Choose a file no larger than 25 MB.'
    setFileError(problem)
    if (problem) {
      (form.elements.namedItem('file') as HTMLElement | null)?.focus()
      return
    }
    if (submissionDetails) {
      const originalTime = data.get('original_timestamp')
      if (typeof originalTime === 'string' && originalTime) {
        const time = new Date(originalTime)
        if (Number.isNaN(time.getTime())) {
          setError('Enter a valid original timestamp.')
          const timestampInput = form.elements.namedItem('original_timestamp') as HTMLElement | null
          timestampInput?.focus()
          return
        }
        data.set('original_timestamp', time.toISOString())
      } else {
        data.delete('original_timestamp')
      }
    }
    const result = await submit((token, signal) => submitEvidence(token, id, data, signal),
      'The upload could not be confirmed. Check submitted evidence before retrying.')
    if (result) {
      form.reset()
      setUploaded(true)
      onUploaded()
    }
  }

  return (
    <Card className="case-panel">
      <h2>Upload evidence</h2>
      <p>Choose an original file relevant to this case. Upload each file separately.</p>
      <form className="case-form" aria-busy={busy} onSubmit={event => void upload(event)}>
        <Input label="Evidence file" type="file" name="file" accept={evidenceAccept} error={fileError}
          description="PNG, JPEG, WebP, EML, TXT, ZIP, or PDF. Maximum file size: 25 MiB." />
        <Select label="Source platform" name="source_platform" defaultValue="" required>
          <option value="" disabled>Select a platform</option>
          {Object.entries(platforms).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </Select>
        {submissionDetails && <>
          <Input label="Sender identifier (optional)" name="sender_identifier" maxLength={255} />
          <Input label="Original timestamp (optional)" type="datetime-local" name="original_timestamp"
            description="Enter the timestamp in your local time." />
        </>}
        <Textarea label="Evidence description (optional)" name="description" maxLength={2000} />
        {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
        {uploaded && <p className="auth-notice" role="status">Evidence uploaded successfully.</p>}
        <div><Button type="submit" disabled={busy}>{busy ? 'Uploading…' : 'Upload evidence'}</Button></div>
      </form>
    </Card>
  )
}

