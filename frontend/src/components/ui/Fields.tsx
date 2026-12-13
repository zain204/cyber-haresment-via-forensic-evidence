import { useId } from 'react'
import type { ComponentPropsWithRef, ReactNode } from 'react'

interface FieldDetails {
  label: string
  description?: string
  error?: string
}

interface FieldFrameProps extends FieldDetails {
  id: string
  children: ReactNode
}

function FieldFrame({ id, label, description, error, children }: FieldFrameProps) {
  return (
    <div className="ui-field">
      <label htmlFor={id}>{label}</label>
      {children}
      {description && <p id={`${id}-description`} className="ui-field__hint">{description}</p>}
      {error && <p id={`${id}-error`} className="ui-field__error">{error}</p>}
    </div>
  )
}

function getDescriptions(id: string, details: FieldDetails, externalId?: string) {
  return [
    externalId,
    details.description && `${id}-description`,
    details.error && `${id}-error`,
  ].filter(Boolean).join(' ') || undefined
}

export function Input({
  id, label, description, error, className = '', trailing, 'aria-describedby': describedBy, ...props
}: ComponentPropsWithRef<'input'> & FieldDetails & { trailing?: ReactNode }) {
  const generatedId = useId()
  const fieldId = id ?? generatedId
  const details = { label, description, error }

  const control = <input {...props} id={fieldId} className={`ui-control ${className}`}
    aria-invalid={error ? true : props['aria-invalid']}
    aria-describedby={getDescriptions(fieldId, details, describedBy)} />
  return <FieldFrame id={fieldId} {...details}>
    {trailing ? <div className="ui-field__with-action">{control}{trailing}</div> : control}
  </FieldFrame>
}

export function Textarea({
  id, label, description, error, className = '', 'aria-describedby': describedBy, ...props
}: ComponentPropsWithRef<'textarea'> & FieldDetails) {
  const generatedId = useId()
  const fieldId = id ?? generatedId
  const details = { label, description, error }

  return (
    <FieldFrame id={fieldId} {...details}>
      <textarea {...props} id={fieldId} className={`ui-control ${className}`}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={getDescriptions(fieldId, details, describedBy)} />
    </FieldFrame>
  )
}

export function Select({
  id, label, description, error, className = '', 'aria-describedby': describedBy, ...props
}: ComponentPropsWithRef<'select'> & FieldDetails) {
  const generatedId = useId()
  const fieldId = id ?? generatedId
  const details = { label, description, error }

  return (
    <FieldFrame id={fieldId} {...details}>
      <select {...props} id={fieldId} className={`ui-control ${className}`}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={getDescriptions(fieldId, details, describedBy)} />
    </FieldFrame>
  )
}
