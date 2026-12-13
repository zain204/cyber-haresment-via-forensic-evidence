import { useEffect, useId, useRef, useState } from 'react'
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
  const hintId = useId()
  const region = useRef<HTMLDivElement>(null)
  const table = useRef<HTMLTableElement>(null)
  const [overflow, setOverflow] = useState(false)

  useEffect(() => {
    const viewport = region.current
    const content = table.current
    if (!viewport || !content) return
    const update = () => setOverflow(viewport.scrollWidth > viewport.clientWidth + 1)
    const resize = new ResizeObserver(update)
    resize.observe(viewport)
    resize.observe(content)
    return () => resize.disconnect()
  }, [])

  return (
    <div className="ui-table-frame">
      <p className="ui-table-hint" id={hintId} hidden={!overflow}>Scroll horizontally to see more columns.</p>
      <div ref={region} className="ui-table-container" role="region" aria-labelledby={captionId}
        aria-describedby={overflow ? hintId : undefined} tabIndex={overflow ? 0 : -1}>
        <table {...props} ref={table} className={`ui-table ${className}`}>
          <caption id={captionId}>{caption}</caption>
          {children}
        </table>
      </div>
    </div>
  )
}
