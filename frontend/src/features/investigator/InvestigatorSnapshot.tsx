import { useCallback } from 'react'
import { Button } from '../../components/ui/Button'
import { LoadingIndicator } from '../../components/ui/Feedback'
import { Card } from '../../components/ui/Surfaces'
import { listEvidence, priorities } from '../complainant/cases-api'
import type { CaseRecord } from '../complainant/cases-api'
import { useCaseResource } from '../complainant/useCaseResource'

export function InvestigatorSnapshot({ cases, recent }: { cases: CaseRecord[]; recent: CaseRecord[] }) {
  const recentIds = recent.map(item => item.id).join(',')
  const load = useCallback(async (token: string, signal: AbortSignal) => {
    const files = (await Promise.all(recentIds.split(',').map(id => listEvidence(token, id, signal)))).flat()
    return {
      total: files.length,
      verified: files.filter(file => file.integrity_status === 'verified').length,
      mismatched: files.filter(file => file.integrity_status === 'tampered').length,
    }
  }, [recentIds])
  const { result, reload, retrySession } = useCaseResource(load)

  return (
    <div className="investigation-columns">
      <Card className="case-panel">
        <h2>Case priorities</h2>
        <dl className="case-details">
          {Object.entries(priorities).map(([priority, label]) => (
            <div className="investigation-stat" key={priority}>
              <dt>{label}</dt><dd>{cases.filter(item => item.priority === priority).length}</dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card className="case-panel">
        <h2>Evidence in recent cases</h2>
        <p>Files across the {recent.length} most recently updated assigned {recent.length === 1 ? 'case' : 'cases'}.</p>
        {!result && <LoadingIndicator label="Loading evidence statistics" />}
        {result && ('error' in result
          ? <div><p role="alert">{result.error}</p><Button size="small" variant="secondary"
            onClick={result.unauthorized ? retrySession : reload}>Retry evidence statistics</Button></div>
          : <dl className="case-details">
            <dt>Submitted files</dt><dd>{result.data.total}</dd>
            <dt>Verified files</dt><dd>{result.data.verified}</dd>
            <dt>Integrity failures</dt><dd>{result.data.mismatched}</dd>
          </dl>)}
      </Card>
    </div>
  )
}
