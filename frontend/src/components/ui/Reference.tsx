import { Copy } from 'lucide-react'
import { useState } from 'react'
import { shortReference } from '../../features/labels'
import { Button } from './Button'

export function Reference({ value, label = 'Account ID' }: { value: string; label?: string }) {
  const [notice, setNotice] = useState('')
  async function copy() {
    try {
      await navigator.clipboard.writeText(value)
      setNotice('Copied.')
    } catch {
      setNotice('Select the identifier to copy it manually.')
    }
  }
  return <details className="record-reference">
    <summary>{label} · {shortReference(value)}</summary>
    <div><code>{value}</code>
      <Button size="small" variant="secondary" onClick={() => void copy()}>
        <Copy size={14} aria-hidden="true" /> Copy
      </Button>
      {notice && <span role="status">{notice}</span>}
    </div>
  </details>
}
