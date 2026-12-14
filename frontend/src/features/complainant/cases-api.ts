import { AuthApiError, request, requestFile } from '../auth/auth-api'
import type { ApiRequestOptions } from '../auth/auth-api'

export const statuses = {
  submitted: 'Submitted',
  under_investigation: 'Under Investigation',
  resolved: 'Resolved',
  closed: 'Closed',
} as const

export const caseStatusTones = {
  submitted: 'neutral',
  under_investigation: 'warning',
  resolved: 'success',
  closed: 'neutral',
} as const

export const integrityTones = { unverified: 'warning', verified: 'success', tampered: 'danger' } as const

export const priorities = { low: 'Low', medium: 'Medium', high: 'High', critical: 'Critical' } as const
export const platforms = { email: 'Email', whatsapp: 'WhatsApp', sms: 'SMS', instagram: 'Instagram', facebook: 'Facebook', other: 'Other' } as const
export const caseRoot = '/workspace/complainant/cases'
export const maxEvidenceBytes = 25 * 1024 * 1024
export const evidenceAccept = '.png,.jpg,.jpeg,.webp,.eml,.txt,.zip,.pdf'
export const isCaseId = (id: string) => /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id)

export interface CaseInput {
  title: string
  description: string
  accused_identifier: string | null
  incident_date: string | null
}

export interface CaseRecord extends CaseInput {
  id: string
  case_number: string
  complainant_id: string
  status: keyof typeof statuses
  priority: keyof typeof priorities
  created_at: string
  updated_at: string
  closed_at: string | null
}

export interface EvidenceRecord {
  id: string
  evidence_number: string
  original_filename: string
  file_size: number
  created_at: string
  source_platform: keyof typeof platforms
  integrity_status: 'unverified' | 'verified' | 'tampered'
  uploaded_by: string
  mime_type: string
  evidence_type: string
  sender_identifier: string | null
  original_timestamp: string | null
  description: string | null
  sha256_hash: string
  is_encrypted: boolean
  status: string
  last_verified_at: string | null
  parsed_metadata: Record<string, unknown> | null
}

export interface CustodyRecord {
  id: string
  action: string
  created_at: string
  performed_by?: string | null
  description: string | null
}

function bearerOptions(token: string, options: ApiRequestOptions): ApiRequestOptions {
  const headers = new Headers(options.headers)
  headers.set('Authorization', `Bearer ${token}`)
  return { ...options, headers }
}

export async function authorized<T>(path: string, token: string, options: ApiRequestOptions): Promise<T> {
  return await request(path, bearerOptions(token, options)) as T
}

export function downloadEvidence(token: string, id: string, signal: AbortSignal) {
  return downloadAuthorizedFile(token, `/evidence/${id}/download`, signal)
}

export function downloadAuthorizedFile(token: string, path: string, signal: AbortSignal) {
  return requestFile(path, bearerOptions(token, { signal }))
}

export async function listCases(token: string, signal: AbortSignal) {
  const records: CaseRecord[] = []
  const limit = 200
  for (let offset = 0; ; offset += limit) {
    const page = await authorized<CaseRecord[]>(`/cases?limit=${limit}&offset=${offset}`, token, { signal })
    records.push(...page)
    if (page.length < limit) break
  }
  return [...new Map(records.map(item => [item.id, item])).values()]
}

export function createCase(token: string, input: CaseInput, signal: AbortSignal) {
  return authorized<CaseRecord>('/cases', token, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input), signal,
  })
}

export async function readCase(token: string, id: string, signal: AbortSignal) {
  if (!isCaseId(id)) throw new AuthApiError(404)
  const record = await authorized<CaseRecord>(`/cases/${id}`, token, { signal })
  const evidence = await listEvidence(token, id, signal)
  return { record, evidence }
}

export function listEvidence(token: string, id: string, signal: AbortSignal) {
  return authorized<EvidenceRecord[]>(`/cases/${id}/evidence`, token, { signal })
}

export function submitEvidence(token: string, id: string, body: FormData, signal: AbortSignal) {
  return authorized<EvidenceRecord>(`/cases/${id}/evidence`, token, { method: 'POST', body, signal })
}

export function readCustody(token: string, id: string, signal: AbortSignal) {
  return authorized<CustodyRecord[]>(`/evidence/${id}/custody`, token, { signal })
}

export function caseError(error: unknown, fallback: string) {
  if (!(error instanceof AuthApiError)) return fallback
  switch (error.status) {
    case 400: return 'The server rejected the submitted data. Check the form and file format.'
    case 401: return 'Your session needs to be renewed.'
    case 403:
    case 404: return 'This record is unavailable to your account.'
    case 409: return 'The submission conflicts with the current case or an existing file.'
    case 413: return 'The file exceeds the server upload limit.'
    case 422: return 'Check the submitted fields and try again.'
    case 429: return 'Too many requests. Wait before trying again.'
    default: return fallback
  }
}

const caseDate = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function formatCaseDate(value: string) {
  return caseDate.format(new Date(value))
}
