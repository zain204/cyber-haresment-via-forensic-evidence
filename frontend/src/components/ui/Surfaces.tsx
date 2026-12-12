import { useId } from 'react'
import type { ComponentPropsWithRef } from 'react'

export function Card({ className = '', ...props }: ComponentPropsWithRef<'div'>) {
  return <div {...props} className={`ui-card ${className}`} />
}

interface BadgeProps extends ComponentPropsWithRef<'span'> {
  tone?: 'neutral' | 'success' | 'warning' | 'danger'
}

export function Badge({ className = '', tone = 'neutral', ...props }: BadgeProps) {
  return <span {...props} className={`ui-badge ${className}`} data-tone={tone} />
}

interface TableProps extends Omit<ComponentPropsWithRef<'table'>, 'title'> {
  caption: string
}

export function Table({ children, caption, className = '', ...props }: TableProps) {
  const captionId = useId()

  return (
    <div className="ui-table-container" role="region" aria-labelledby={captionId} tabIndex={0}>
      <table {...props} className={`ui-table ${className}`}>
        <caption id={captionId}>{caption}</caption>
        {children}
      </table>
    </div>
  )
}
