import { FileText, Paperclip, Upload } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Button } from '../../components/ui/Button'
import { Select } from '../../components/ui/Fields'
import { evidenceAccept, maxEvidenceBytes, platforms } from './cases-api'

export interface Attachment {
  id: number
  file: File
  platform: keyof typeof platforms
  status: 'pending' | 'uploading' | 'uploaded' | 'already-uploaded' | 'failed'
  percent?: number
  error?: string
}

export function evidenceFileError(file: File) {
  if (!file.size) return 'Choose a non-empty evidence file.'
  const extension = file.name.toLowerCase().match(/\.[^.]+$/)?.[0]
  if (!extension || !evidenceAccept.split(',').includes(extension)) return 'Choose a supported evidence format.'
  if (file.size > maxEvidenceBytes) return 'Choose a file no larger than 25 MiB.'
  return ''
}

const previewTypes = new Map([
  ['png', 'image/png'], ['jpg', 'image/jpeg'], ['jpeg', 'image/jpeg'], ['webp', 'image/webp'],
])

function AttachmentPreview({ file }: { file: File }) {
  const [preview, setPreview] = useState('')
  const mime = previewTypes.get(file.name.toLowerCase().split('.').at(-1) ?? '')

  useEffect(() => {
    if (!mime || file.type !== mime || file.size > 2 * 1024 * 1024) return
    // Keep previews local and render only raster formats in an image element.
    const reader = new FileReader()
    reader.onload = () => { if (typeof reader.result === 'string') setPreview(reader.result) }
    reader.readAsDataURL(file)
    return () => { if (reader.readyState === FileReader.LOADING) reader.abort() }
  }, [file, mime])

  return <span className="attachment-preview" aria-hidden="true">
    {preview ? <img src={preview} alt="" onError={() => setPreview('')} /> : <FileText size={22} />}
  </span>
}

const fileSize = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })

export function ComplaintAttachments({ files, busy, saved, problems, onAdd, onRemove, onPlatform }: {
  files: Attachment[]
  busy: boolean
  saved: boolean
  problems: string[]
  onAdd: (files: File[]) => void
  onRemove: (id: number) => void
  onPlatform: (id: number, platform: Attachment['platform']) => void
}) {
  return <section className="complaint-attachments" aria-labelledby="complaint-attachments-title">
    <h2 id="complaint-attachments-title"><Paperclip size={19} aria-hidden="true" /> Evidence attachments <small>Optional</small></h2>
    <label className="attachment-drop" aria-disabled={busy} onDragOver={event => event.preventDefault()}
      onDrop={event => { event.preventDefault(); if (!busy) onAdd(Array.from(event.dataTransfer.files)) }}>
      <input type="file" multiple accept={evidenceAccept} disabled={busy} className="sr-only" aria-label="Browse evidence files"
        onChange={event => {
          onAdd(Array.from(event.currentTarget.files ?? []))
          event.currentTarget.value = ''
        }} />
      <Upload size={21} aria-hidden="true" />
      <span><strong>Browse files</strong> or drag them here</span>
      <small>PNG, JPEG, WebP, EML, TXT, ZIP or PDF. Up to 25 MiB per file.</small>
    </label>
    {problems.length > 0 && <ul className="auth-notice attachment-problems" data-tone="error" role="alert">
      {problems.map((problem, index) => <li key={index}>{problem}</li>)}
    </ul>}
    {files.length > 0 && <ul className="attachment-list" aria-label="Selected evidence files">
      {files.map(({ id, file, platform, status, percent, error }) => {
        const complete = status === 'uploaded' || status === 'already-uploaded'
        return <li className="attachment-row" key={id}>
          <AttachmentPreview file={file} />
          <div className="attachment-file">
            <strong>{file.name}</strong>
            <small>{file.size < 1024 ? `${file.size} bytes` : file.size < 1024 ** 2
              ? `${fileSize.format(file.size / 1024)} KiB` : `${fileSize.format(file.size / 1024 ** 2)} MiB`}</small>
            {complete && <p role="status">{status === 'uploaded' ? 'Uploaded' : 'Already attached to this case'}</p>}
          </div>
          {!complete && <Select label="Source platform" aria-label={`Source platform for ${file.name}`}
            disabled={busy} value={platform} onChange={event => onPlatform(id, event.target.value as Attachment['platform'])}>
            {Object.entries(platforms).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>}
          {!complete && <Button size="small" variant="secondary" disabled={busy}
            aria-label={`Remove ${file.name} from the upload queue`} onClick={() => onRemove(id)}>Remove</Button>}
          {status === 'uploading' && <div className="attachment-transfer">
            <span role="status">{percent === 100 ? 'File sent. Waiting for confirmation…' : 'Uploading…'}</span>
            {percent !== 100 && <progress max={100} value={percent} aria-label={`Upload progress for ${file.name}`} />}
          </div>}
          {error && <p className="auth-notice attachment-transfer" data-tone="error" role="alert">{error}</p>}
          {saved && status === 'pending' && <small className="attachment-transfer">Waiting to upload</small>}
        </li>
      })}
    </ul>}
  </section>
}
