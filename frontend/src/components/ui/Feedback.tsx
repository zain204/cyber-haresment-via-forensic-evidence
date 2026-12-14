import { LoaderCircle } from 'lucide-react'
import type { ReactNode } from 'react'
import { Card } from './Surfaces'

export function LoadingIndicator({ label = 'Loading' }: { label?: string }) {
  return (
    <span className="ui-loading" role="status">
      <LoaderCircle size={18} aria-hidden="true" />
      <span>{label}</span>
    </span>
  )
}

interface StateProps {
  title: string
  description: string
  action?: ReactNode
}

export function EmptyState({ title, description, action }: StateProps) {
  return (
    <Card className="ui-state">
      <p className="ui-state__title">{title}</p>
      <p>{description}</p>
      {action}
    </Card>
  )
}

export function ErrorState({ title, description, action }: StateProps) {
  return (
    <Card className="ui-state ui-state--error">
      <div role="alert">
        <p className="ui-state__title">{title}</p>
        <p>{description}</p>
      </div>
      {action}
    </Card>
  )
}
