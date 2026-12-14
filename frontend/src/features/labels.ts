const activities = new Map(Object.entries({
  'admin.user_update': 'Account Updated',
  'analysis.review': 'Analysis Reviewed',
  'auth.admin_profile_updated': 'Administrator Profile Updated',
  'auth.admin_profile_verification_failed': 'Profile Verification Failed',
  'auth.admin_recovery': 'Administrator Recovery',
  'auth.admin_setup': 'Administrator Registered',
  'auth.login': 'Signed In',
  'auth.login_failed': 'Failed Login Attempt',
  'auth.logout': 'Signed Out',
  'auth.register': 'Account Registered',
  'auth.token_refresh': 'Session Refreshed',
  'auth.token_replay': 'Session Token Reuse Detected',
  'case.assign_investigator': 'Investigator Assigned',
  'case.unassign_investigator': 'Investigator Removed',
  'case.create': 'Case Created',
  'case.update': 'Case Updated',
  'evidence.analyze': 'Evidence Analyzed',
  'evidence.download': 'Evidence Downloaded',
  'evidence.parse': 'Evidence Parsed',
  'evidence.upload': 'Evidence Uploaded',
  'evidence.verify': 'Evidence Integrity Check',
  'report.download': 'Forensic Report Downloaded',
  'report.generate': 'Forensic Report Generated',
  'report.integrity_failed': 'Report Integrity Check Failed',
  'user.create': 'User Account Created',
  verified: 'Integrity Check',
  not_verified: 'Not Verified',
  under_investigation: 'Under Investigation',
  report_generated: 'Forensic Report Generated',
  tampered: 'Integrity Failure',
  whatsapp: 'WhatsApp',
  sms: 'SMS',
  ocr: 'OCR',
  pdf: 'PDF',
  ai: 'AI',
  id: 'ID',
  eml: 'Email',
}))

export function formatLabel(value: string): string {
  return activities.get(value) ?? value.split(/[_.\s-]+/).filter(Boolean)
    .map(word => ['sms', 'ocr', 'pdf', 'ai', 'id'].includes(word) ? word.toUpperCase() : word.charAt(0).toUpperCase() + word.slice(1)).join(' ')
}

export function integrityLabel(value: string) {
  return value === 'verified' ? 'Verified' : formatLabel(value)
}

// Only transform server-generated titles. Message senders and evidence text are original content.
export function timelineTitle(event: { event_type: string; title: string }) {
  if (!['custody', 'review', 'analysis'].includes(event.event_type)) return event.title
  return event.title.replace(/: ([a-z_]+)(?: \/ ([a-z_]+))?$/, (_, label: string, severity?: string) =>
    ' · ' + formatLabel(label) + (severity ? ' / ' + formatLabel(severity) : ''))
}

export function shortReference(value: string) {
  return value.length > 16 ? value.slice(0, 8) + '…' + value.slice(-4) : value
}
