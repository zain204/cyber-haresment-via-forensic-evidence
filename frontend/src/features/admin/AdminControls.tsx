import type { ReactNode } from 'react'
import { Button } from '../../components/ui/Button'
import { ErrorState, LoadingIndicator } from '../../components/ui/Feedback'

export const adminPageSize = 10

export function AdminResult<T>({ resource, label, children }: {
  resource: { result?: { data: T } | { error: string; unauthorized: boolean }; reload: () => void; retrySession: () => void }
  label: string
  children: (data: T) => ReactNode
}) {
  const { result, reload, retrySession } = resource
  if (!result) return <LoadingIndicator label={`Loading ${label}`} />
  if ('error' in result) return <ErrorState title={`Could not load ${label}`} description={result.error}
    action={<Button variant="secondary" onClick={result.unauthorized ? retrySession : reload}>
      {result.unauthorized ? 'Reconnect' : 'Retry'}
    </Button>} />
  return children(result.data)
}

export function AdminPagination({ page, total, onPage, label }: {
  page: number; total: number; onPage: (page: number) => void; label: string
}) {
  if (!total) return null
  const start = page * adminPageSize
  return (
    <nav className="case-pagination" aria-label={label}>
      <Button variant="secondary" disabled={!page} onClick={() => onPage(page - 1)}>Previous</Button>
      <span role="status">{start + 1}–{Math.min(start + adminPageSize, total)} of {total}</span>
      <Button variant="secondary" disabled={start + adminPageSize >= total} onClick={() => onPage(page + 1)}>Next</Button>
    </nav>
  )
}
