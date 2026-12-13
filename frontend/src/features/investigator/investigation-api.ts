import { authorized } from '../complainant/cases-api'
import type { CaseRecord, EvidenceRecord } from '../complainant/cases-api'

export const investigationRoot = '/workspace/investigator/cases'

export const statusTransitions: Record<CaseRecord['status'], readonly CaseRecord['status'][]> = {
  submitted: ['under_investigation', 'closed'],
  under_investigation: ['resolved', 'closed'],
  resolved: ['under_investigation', 'closed'],
  closed: [],
}

type InvestigationUpdate = Partial<Pick<CaseRecord, 'status' | 'priority'>>

export function updateInvestigation(token: string, id: string, updates: InvestigationUpdate, signal: AbortSignal) {
  return authorized<CaseRecord>(`/cases/${id}`, token, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
    signal,
  })
}

interface ActivityEvent {
  occurred_at: string
  event_type: string
  title: string
  reference_id: string
}

interface ActivityPage {
  total_events: number
  truncated: boolean
  events: ActivityEvent[]
}

export async function recentActivity(token: string, id: string, signal: AbortSignal) {
  const path = `/cases/${id}/timeline?include_messages=false&limit=8`
  const first = await authorized<ActivityPage>(path, token, { signal })
  const page = first.total_events > 8
    ? await authorized<ActivityPage>(`${path}&offset=${first.total_events - 8}`, token, { signal })
    : first
  return { ...page, events: [...page.events].reverse() }
}

interface VerificationResult {
  matches: boolean
  integrity_status: EvidenceRecord['integrity_status']
  computed_hash: string | null
  reason: string | null
  verified_at: string | null
}

export function verifyEvidence(token: string, id: string, signal: AbortSignal) {
  return authorized<VerificationResult>(`/evidence/${id}/verify`, token, { method: 'POST', signal })
}
