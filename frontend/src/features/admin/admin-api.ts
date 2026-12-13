import type { UserRole } from '../auth/auth-api'
import { authorized } from '../complainant/cases-api'
import type { CaseRecord } from '../complainant/cases-api'

export const adminRoot = '/workspace/admin'
export const assignmentSummaryLimit = 24
export const roles: Record<UserRole, string> = { admin: 'Administrator', investigator: 'Investigator', complainant: 'Complainant' }

export interface Account {
  id: string
  full_name: string
  email: string
  phone: string | null
  role: UserRole
  is_active: boolean
  created_at: string
}

export interface Assignment {
  id: string
  investigator_id: string
  assigned_by: string | null
  assigned_at: string
  is_active: boolean
}

interface Statistics {
  generated_at: string
  users_by_role: Record<string, number>
  users_active: number
  users_inactive: number
  cases_by_status: Record<string, number>
  cases_by_priority: Record<string, number>
  evidence_total: number
  evidence_by_integrity: Record<string, number>
  failed_logins_last_24h: number
}

export interface AuditEvent {
  id: string
  user_id: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  created_at: string
  details?: { changed_fields?: unknown } | null
}

interface AuditPage {
  total: number
  items: AuditEvent[]
}

export async function listAccounts(token: string, signal: AbortSignal) {
  const users = new Map<string, Account>()
  const limit = 200
  for (let offset = 0; ; offset += limit) {
    const page = await authorized<Account[]>(`/users?limit=${limit}&offset=${offset}`, token, { signal })
    page.forEach(user => users.set(user.id, user))
    if (page.length < limit) return [...users.values()]
  }
}

export function readStatistics(token: string, signal: AbortSignal) {
  return authorized<Statistics>('/admin/stats', token, { signal })
}

export function readAudit(token: string, signal: AbortSignal, filters: URLSearchParams) {
  return authorized<AuditPage>(`/admin/audit-logs?${filters}`, token, { signal })
}

export function auditActions(token: string, signal: AbortSignal) {
  return authorized<string[]>('/admin/audit-logs/actions', token, { signal })
}

export function readAssignments(token: string, caseId: string, signal: AbortSignal) {
  return authorized<Assignment[]>(`/cases/${caseId}/assignments`, token, { signal })
}

export async function assignmentRows(token: string, signal: AbortSignal, cases: CaseRecord[]) {
  const rows: { record: CaseRecord; assignments: Assignment[] }[] = []
  for (let index = 0; index < cases.length; index += 6) {
    const batch = await Promise.all(cases.slice(index, index + 6).map(async record => ({
      record, assignments: await readAssignments(token, record.id, signal),
    })))
    rows.push(...batch)
  }
  return rows
}

export async function recentAssignmentRows(token: string, signal: AbortSignal) {
  const cases = await authorized<CaseRecord[]>(`/cases?limit=${assignmentSummaryLimit + 1}`, token, { signal })
  return { limited: cases.length > assignmentSummaryLimit, rows: await assignmentRows(token, signal, cases.slice(0, assignmentSummaryLimit)) }
}

function json<T>(token: string, path: string, method: 'POST' | 'PATCH', body: object, signal: AbortSignal) {
  return authorized<T>(path, token, {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
  })
}

export function createAccount(token: string, input: Pick<Account, 'full_name' | 'email' | 'phone' | 'role'> & { password: string }, signal: AbortSignal) {
  return json<Account>(token, '/users', 'POST', input, signal)
}

export function updateAccount(token: string, id: string, input: Partial<Pick<Account, 'role' | 'is_active'>>, signal: AbortSignal) {
  return json<Account>(token, `/admin/users/${id}`, 'PATCH', input, signal)
}

export function addAssignment(token: string, caseId: string, investigatorId: string, signal: AbortSignal) {
  return json<Assignment>(token, `/cases/${caseId}/assignments`, 'POST', { investigator_id: investigatorId }, signal)
}

export async function removeAssignment(token: string, caseId: string, investigatorId: string, signal: AbortSignal) {
  await authorized(`/cases/${caseId}/assignments/${investigatorId}`, token, { method: 'DELETE', signal })
  return true
}
