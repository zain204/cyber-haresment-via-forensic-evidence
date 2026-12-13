import { authorized, downloadAuthorizedFile } from '../complainant/cases-api'

export const categories = ['blackmail', 'threat', 'sexual_harassment', 'stalking', 'hate_speech', 'defamation', 'none'] as const
export const severities = ['low', 'medium', 'high', 'critical'] as const
type Category = typeof categories[number]
type Severity = typeof severities[number]
export type Decision = 'confirmed' | 'modified' | 'rejected'
export const formatLabel = (value: string) => value.replaceAll('_', ' ')

export interface ReviewInput {
  decision: Decision
  final_category: Category | null
  final_severity: Severity | null
  comments: string | null
}

interface Review extends ReviewInput {
  id: string
  reviewer_id: string
  created_at: string
}

export interface Analysis {
  id: string
  language: string
  category: Category
  severity: Severity
  confidence: number
  ocr_text: string | null
  model_version: string
  details: { source?: string; messages_analyzed?: number; truncated?: boolean; characters_analyzed?: number; ocr_model_version?: string; ocr_confidence?: number | null; scores?: Record<string, number> } | null
  created_at: string
  review_status: Decision | 'pending'
  effective_category: Category | null
  effective_severity: Severity | null
  reviews: Review[]
}

interface Message {
  id: string
  sender: string | null
  message_text: string
  sent_at: string | null
  extraction_method: string
}

interface ReportInput {
  title: string | null
  summary: string | null
  include_messages: boolean
}

export interface Report {
  id: string
  report_number: string
  generated_by: string
  title: string
  summary: string | null
  status: 'draft' | 'final'
  file_sha256: string | null
  created_at: string
}

export interface IntegrityProof {
  verdict: 'authentic' | 'tampered' | 'ledger_compromised' | 'not_anchored'
  file_matches_database: boolean
  file_reason: string | null
  ledger_record_found: boolean
  ledger_matches_file: boolean
  chain: { valid: boolean; total_records: number; verified_records: number; reason: string | null }
  checked_at: string
  ledger_records?: { id: string; event_type: string; ledger_type: string; created_at: string }[]
}

interface TimelineEvent {
  occurred_at: string
  event_type: string
  time_source: 'system' | 'content'
  title: string
  description: string | null
  actor_id: string | null
  evidence_number: string | null
  reference_id: string | null
}

const post = <T>(token: string, path: string, signal: AbortSignal, timeoutMs: number, body?: object) =>
  authorized<T>(path, token, { method: 'POST', signal, timeoutMs, ...(body && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }) })

interface TimelinePage {
  total_events: number
  truncated: boolean
  undated_message_count: number
  events: TimelineEvent[]
}

export const timelineBatchSize = 250

export async function readTimeline(token: string, id: string, messages: boolean, batch: number, ascending: boolean, signal: AbortSignal) {
  const path = `/cases/${id}/timeline?include_messages=${messages}`
  const read = (offset: number, limit: number) => authorized<TimelinePage>(`${path}&limit=${limit}&offset=${offset}`, token, { signal })
  if (ascending) return read(batch * timelineBatchSize, timelineBatchSize)
  const first = await read(0, batch === 0 ? timelineBatchSize : 1)
  if (batch === 0 && first.total_events <= timelineBatchSize) return first
  const remaining = first.total_events - batch * timelineBatchSize
  if (remaining < 1) return { ...first, events: [] }
  return read(Math.max(0, remaining - timelineBatchSize), Math.min(remaining, timelineBatchSize))
}

export const readAnalysis = (token: string, id: string, signal: AbortSignal) =>
  authorized<Analysis[]>(`/evidence/${id}/analysis`, token, { signal })
export const runAnalysis = (token: string, id: string, signal: AbortSignal) =>
  post<Analysis>(token, `/evidence/${id}/analyze`, signal, 130000)
export const parseEvidence = (token: string, id: string, signal: AbortSignal) =>
  post<{ message_count: number; entity_count: number; warnings: string[] }>(token, `/evidence/${id}/parse`, signal, 60000)
export const readMessages = (token: string, id: string, offset: number, signal: AbortSignal) =>
  authorized<Message[]>(`/evidence/${id}/messages?limit=20&offset=${offset}`, token, { signal })
export const submitReview = (token: string, id: string, input: ReviewInput, signal: AbortSignal) =>
  post<Review>(token, `/analysis/${id}/reviews`, signal, 30000, input)
export const readEvidenceProof = (token: string, id: string, signal: AbortSignal) =>
  authorized<IntegrityProof>(`/verification/evidence/${id}`, token, { signal })
export const readReports = (token: string, id: string, signal: AbortSignal) =>
  authorized<Report[]>(`/cases/${id}/reports`, token, { signal })
export const generateReport = (token: string, id: string, input: ReportInput, signal: AbortSignal) =>
  post<Report>(token, `/cases/${id}/reports`, signal, 60000, input)
export const readReportProof = (token: string, id: string, signal: AbortSignal) =>
  authorized<IntegrityProof>(`/reports/${id}/verify`, token, { signal })
export const downloadReport = (token: string, id: string, signal: AbortSignal) =>
  downloadAuthorizedFile(token, `/reports/${id}/download`, signal)
