import {
  ClipboardList, FileSearch, FileText, FileUp, Fingerprint, FolderOpen,
  Link2, LockKeyhole, ScrollText, ShieldCheck, UserRound, UsersRound,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import type { UserRole } from '../auth/auth-api'

interface RolePermission {
  title: string
  description: string
  icon: LucideIcon
}

interface WorkspaceRole {
  label: string
  title: string
  summary: string
  icon: LucideIcon
  permissions: RolePermission[]
}

export const workspaceRoles: Record<UserRole, WorkspaceRole> = {
  complainant: {
    label: 'Complainant',
    title: 'Complainant workspace',
    summary: 'Your account is the starting point for reporting an incident and keeping track of the cases you submit.',
    icon: LockKeyhole,
    permissions: [
      { title: 'Personal cases', description: 'Open and view cases under your own account.', icon: FolderOpen },
      { title: 'Evidence submission', description: 'Attach supporting files to your open cases.', icon: FileUp },
      { title: 'Evidence history', description: 'View evidence records and recorded custody actions in your cases.', icon: Link2 },
    ],
  },
  investigator: {
    label: 'Investigator',
    title: 'Investigator workspace',
    summary: 'Your access follows active case assignments, from evidence examination through to documented findings.',
    icon: Fingerprint,
    permissions: [
      { title: 'Assigned cases', description: 'Review assigned cases and update their status or priority.', icon: ClipboardList },
      { title: 'Evidence examination', description: 'Check file integrity, inspect extracted content, and review custody records.', icon: FileSearch },
      { title: 'Timelines and reports', description: 'Reconstruct case activity and generate or verify forensic reports.', icon: FileText },
    ],
  },
  admin: {
    label: 'Administrator',
    title: 'Administrator workspace',
    summary: 'Your role manages access, investigation assignments, and oversight of activity in the system.',
    icon: ShieldCheck,
    permissions: [
      { title: 'User management', description: 'Manage user roles and account status.', icon: UsersRound },
      { title: 'Case assignments', description: 'Assign or unassign investigators and oversee cases.', icon: UserRound },
      { title: 'Audit and access records', description: 'Review system events and recorded sign-in attempts.', icon: ScrollText },
    ],
  },
}
