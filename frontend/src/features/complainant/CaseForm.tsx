import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Input, Textarea } from '../../components/ui/Fields'
import { Card } from '../../components/ui/Surfaces'
import { caseRoot, createCase } from './cases-api'
import { useCaseMutation } from './useCaseResource'

export function CaseForm() {
  const navigate = useNavigate()
  const { busy, error, submit } = useCaseMutation()
  const [validation, setValidation] = useState({ title: '', description: '', accused: '', date: '' })

  async function submitComplaint(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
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
    const created = await submit((token, signal) => createCase(token, {
      title, description, accused_identifier: accused || null, incident_date: incident?.toISOString() ?? null,
    }, signal), 'The complaint could not be confirmed. Check My cases before submitting again.')
    if (created) void navigate(`${caseRoot}/${created.id}`, { replace: true, state: { created: true } })
  }

  return (
    <>
      <header className="case-heading"><div><h1>Submit a complaint</h1><p>Tell us what happened. You can add evidence after creating the case.</p></div></header>
      <Card className="case-panel">
        <form className="case-form" noValidate aria-busy={busy} onSubmit={event => void submitComplaint(event)}>
          <Input label="Complaint title" name="title" required error={validation.title} />
          <Textarea label="Description" name="description" description="Describe what happened, where it happened, and how often. You can upload supporting files next." required error={validation.description} />
          <Input label="Account or identifier involved (optional)" name="accused_identifier" error={validation.accused} />
          <Input label="Incident date and time (optional)" name="incident_date" type="datetime-local" description="Use your local time. Leave this blank if you are unsure." error={validation.date} />
          {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
          <div className="case-actions">
            <Button type="submit" disabled={busy}>{busy ? 'Submitting…' : 'Submit complaint'}</Button>
            <Link className="auth-link" to={caseRoot}>Cancel</Link>
          </div>
        </form>
      </Card>
    </>
  )
}
