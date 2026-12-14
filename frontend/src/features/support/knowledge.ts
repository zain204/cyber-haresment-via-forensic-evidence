import type { UserRole } from '../auth/auth-api'

export type Audience = 'public' | UserRole
type HelpLink = readonly [label: string, path: string]

export interface HelpTopic {
  id: string
  question: string
  keywords: string[]
  answer: string
  roleAnswers?: Partial<Record<Audience, string>>
  roles?: Audience[]
  links?: Partial<Record<Audience | 'all', HelpLink>>
}

const myCases = ['My cases', '/workspace/complainant/cases'] as const
const assigned = ['Assigned cases', '/workspace/investigator/cases'] as const
const managed = ['Case management', '/workspace/admin/cases'] as const
const staff = ['investigator', 'admin'] satisfies Audience[]
const staffCases = { investigator: assigned, admin: managed }
const staffUpload = 'Open a case you can access and find Upload evidence. Choose a file and its source platform, add any available metadata, and upload it. Supported files are PNG, JPEG, WebP, EML, TXT, ZIP and PDF, up to 25 MiB each. A closed case cannot accept files.'

export const topics: HelpTopic[] = [
  {
    id: 'overview', question: 'How does the system work?',
    keywords: ['website features', 'how it works', 'cyber harassment', 'system kya hai', 'madad', 'یہ نظام کیسے کام کرتا ہے', 'سائبر ہراسانی'],
    answer: 'A complainant submits an incident and adds evidence. An administrator can assign a case to an investigator. Authorized staff can examine evidence, verify its integrity, and generate a forensic report. Complainants can follow their own cases.',
    links: { all: ['How it works', '/#workflow'] },
  },
  {
    id: 'register', question: 'How do I register?',
    keywords: ['register', 'sign up', 'create account', 'registration', 'account kaise banaye', 'khata banana', 'اکاؤنٹ کیسے بنائیں', 'رجسٹریشن'],
    answer: 'Open Register, select the User portal, and enter your name, email, and password. Then go to Login and sign in as User. Investigator accounts are created by an administrator. Administrator setup is a separate one-time process.',
    links: { all: ['Register as a user', '/register'] },
  },
  {
    id: 'login', question: 'How do I sign in?',
    keywords: ['login', 'log in', 'sign in', 'portal', 'login kaise karun', 'dakhil hon', 'لاگ ان', 'سائن ان', 'داخل ہوں'],
    answer: 'Open Login and select your role: User, Investigator, or Admin. Enter your registered email and password. If sign-in fails, check your selected portal and credentials. For an investigator account or an access issue, contact your administrator.',
    links: { all: ['Login', '/login'], investigator: ['Investigator Login', '/login?portal=investigator'], admin: ['Admin Login', '/login?portal=admin'] },
  },
  {
    id: 'session', question: 'What if my session expires?',
    keywords: ['logout', 'log out', 'sign out', 'session expired', 'access denied', 'reconnect', 'session khatam', 'logout kaise karun', 'لاگ آؤٹ', 'سیشن ختم'],
    answer: 'Use Reconnect if the workspace offers it, or sign in again through the correct portal. To end your session, use Logout in the workspace header. If the workspace cannot confirm logout, use its retry option.',
    links: { all: ['Login', '/login'], investigator: ['Investigator Login', '/login?portal=investigator'], admin: ['Admin Login', '/login?portal=admin'] },
  },
  {
    id: 'recovery', question: 'What if I cannot access my account?',
    keywords: ['forgot password', 'reset password', 'account recovery', 'password bhool gaya', 'password bhool gayi', 'password yaad nahi', 'پاس ورڈ بھول گیا', 'پاس ورڈ بھول گئی', 'اکاؤنٹ بحالی'],
    answer: 'Check your email and portal on the Login page. The public site has no self-service password reset. Contact your administrator about regular account access. Administrator recovery requires an authorized system operator. Never share a password or setup key in chat.',
    links: { all: ['Login', '/login'] },
  },
  {
    id: 'complaint', question: 'How do I submit a complaint?',
    keywords: ['submit complaint', 'new complaint', 'report harassment', 'file a report', 'complaint kaise karun', 'shikayat darj', 'شکایت کیسے درج کریں', 'شکایت درج'],
    answer: 'Sign in as User and open New complaint. Add a title and describe what happened. You can include the account involved and incident time, and select optional evidence before submitting. After submission, the case appears in My cases.',
    links: { public: ['User Login', '/login'], complainant: ['New complaint', '/workspace/complainant/cases/new'] },
  },
  {
    id: 'attachments', question: 'How do I upload evidence?',
    keywords: ['upload evidence', 'attach files', 'attachments', 'multiple files', 'file format', 'upload failed', 'retry upload', 'file size', 'saboot upload', 'file kaise lagayen', 'ثبوت اپ لوڈ', 'فائل منسلک', 'فائل کا سائز'],
    answer: 'In New complaint, browse or drop evidence files, choose a source platform for each, and remove unwanted files before submitting. The complaint saves first. Retry failed files from the same form, or open the saved case and use Upload evidence. Supported files are PNG, JPEG, WebP, EML, TXT, ZIP and PDF, up to 25 MiB each. Uploads require an open case and the appropriate access.',
    roleAnswers: { investigator: staffUpload, admin: staffUpload },
    links: { public: ['User Login', '/login'], complainant: myCases, ...staffCases },
  },
  {
    id: 'tracking', question: 'How do I track a complaint?',
    keywords: ['my cases', 'track complaint', 'case status', 'search cases', 'case update', 'case ki halat', 'mera case', 'shikayat ka status', 'کیس کی حالت', 'میری شکایات'],
    answer: 'Complainants can open My cases, search by case number or title, and filter by status or priority. Open a case to see its complaint details, recent activity and submitted evidence. Statuses include Submitted, Under Investigation, Resolved and Closed.',
    roleAnswers: {
      investigator: 'Open Assigned cases and select a case to see its current status, priority and recent activity. Use Investigation progress to make a permitted update.',
      admin: 'Open Cases and select a case to see its status, priority, assignments and recent activity. Use Update case for permitted changes.',
    },
    links: { public: ['User Login', '/login'], complainant: myCases, ...staffCases },
  },
  {
    id: 'privacy', question: 'Who can see my evidence?',
    keywords: ['privacy', 'confidentiality', 'encryption', 'private evidence', 'who can see', 'saboot kaun dekh sakta', 'data mehfooz', 'رازداری', 'ثبوت کون دیکھ سکتا ہے'],
    answer: 'Complainants can see their own cases. Investigators can view their active assignments, and authorized administrators oversee cases. Uploaded files are encrypted before storage. Downloads and forensic reports are restricted to authorized staff. Use the case screen for evidence and keep personal details out of this assistant.',
    links: { all: ['Privacy and confidentiality', '/#privacy'] },
  },
  {
    id: 'staff-access', question: 'Can I download evidence or a forensic report?',
    roles: ['public', 'complainant'],
    keywords: ['download evidence', 'download report', 'forensic report', 'verify integrity', 'analysis', 'investigation timeline', 'report kaise milegi', 'saboot download', 'فارنزک رپورٹ', 'ثبوت ڈاؤن لوڈ', 'تجزیہ'],
    answer: 'Original evidence downloads, integrity checks and forensic reports are restricted to authorized staff. A complainant can view submitted evidence, custody history and case activity from My cases.',
    links: { public: ['Evidence protection', '/#evidence-protection'], complainant: myCases },
  },
  {
    id: 'custody', question: 'What is chain of custody?',
    keywords: ['chain of custody', 'custody history', 'evidence history', 'saboot ki tareekh', 'custody record', 'ثبوت کی تاریخ', 'تحویل کا ریکارڈ'],
    answer: 'Custody history records actions such as evidence uploads, downloads and verification. Open an evidence item in an accessible case and select its custody history. Complainants see a limited view. Investigators and administrators can see more detail when authorized.',
    links: { public: ['Evidence protection', '/#evidence-protection'], complainant: myCases, ...staffCases },
  },
  {
    id: 'profile', question: 'Where is my profile?',
    keywords: ['my profile', 'profile', 'account details', 'mera profile', 'meri profile', 'پروفائل', 'اکاؤنٹ کی معلومات'],
    answer: 'Open Profile in your workspace sidebar. The complainant and investigator profiles show registered details and their role. Administrators can edit their own profile from the Admin portal.',
    links: { public: ['Login', '/login'], complainant: ['Profile', '/workspace/complainant/profile'], investigator: ['Profile', '/workspace/investigator/profile'], admin: ['Profile', '/workspace/admin/profile'] },
  },
  {
    id: 'theme', question: 'How do I change the theme?',
    keywords: ['theme', 'dark mode', 'light mode', 'theme badlein', 'dark mode kaise', 'ڈارک موڈ', 'تھیم تبدیل'],
    answer: 'Use the theme button in the page or workspace header to switch between light and dark mode. On narrow screens it may show only the icon.',
  },
  {
    id: 'setup', question: 'How does administrator setup work?',
    roles: ['public', 'admin'],
    keywords: ['admin setup', 'admin already exists', 'administrator already exists', 'register admin', 'setup key', 'admin account banaye', 'ایڈمن رجسٹریشن', 'ایڈمن پہلے سے موجود ہے'],
    answer: 'An authorized operator supplies the one-time setup key for Administrator registration. Once the account exists, use Admin Login. If access needs recovery, contact the authorized system operator. Keep the setup key and passwords out of chat.',
    links: { all: ['Admin Login', '/login?portal=admin'] },
  },
  {
    id: 'assigned', question: 'Where are my assigned cases?',
    roles: ['investigator'],
    keywords: ['assigned cases', 'my assignments', 'investigator dashboard', 'mere assigned cases', 'تفویض شدہ کیس', 'میرے کیس'],
    answer: 'Open Assigned cases. Search by title or case number, filter by status or priority, or sort the list. Open a case to review the complaint, activity and evidence. Access follows an active assignment.',
    links: staffCases,
  },
  {
    id: 'progress', question: 'How do I update case progress?',
    roles: staff,
    keywords: ['update case', 'investigation progress', 'change status', 'priority', 'close case', 'case status badlein', 'کیس کی حالت بدلیں', 'ترجیح'],
    answer: 'Open the case and use Investigation progress as an investigator or Update case as an administrator. Choose a permitted status and priority and confirm the change. Refresh the case if the current state has changed.',
    links: staffCases,
  },
  {
    id: 'integrity', question: 'How do I verify or download evidence?',
    roles: staff,
    keywords: ['verify integrity', 'download evidence', 'sha256', 'sha 256', 'hash mismatch', 'tampered', 'local ledger', 'saboot verify', 'hash kaise check', 'ثبوت کی تصدیق', 'ثبوت ڈاؤن لوڈ'],
    answer: 'Open a case and find the file under Case evidence. Evidence metadata shows its recorded SHA-256. Use Verify integrity to compare the stored file with that hash. Download is available for authorized files that pass the integrity check. Check local ledger shows local ledger verification. Record and investigate any mismatch.',
    links: staffCases,
  },
  {
    id: 'analysis', question: 'How do parsing and analysis work?',
    roles: staff,
    keywords: ['parse evidence', 'parsed text', 'extracted messages', 'entities', 'ai analysis', 'ocr', 'request analysis', 'review analysis', 'message kaise nikalein', 'تجزیہ', 'پیغامات نکالیں'],
    answer: 'In an evidence item, open Analysis and review. Supported files can be parsed, and stored text and analysis results can be reviewed there. Text recognition and classification require a separately configured service. Where a stored analysis result exists, authorized staff can confirm, modify or reject it and record review comments.',
    links: staffCases,
  },
  {
    id: 'timeline', question: 'How do I read the investigation timeline?',
    roles: staff,
    keywords: ['investigation timeline', 'timeline', 'filter events', 'dated messages', 'waqiat ki tarteeb', 'واقعات کی ترتیب', 'تحقیقات کی ٹائم لائن'],
    answer: 'Open the case and expand Investigation timeline under Forensic investigation. Filter by event type, choose a time order, and optionally include dated evidence messages. System timestamps and evidence timestamps are labeled separately.',
    links: staffCases,
  },
  {
    id: 'reports', question: 'How do I generate a forensic report?',
    roles: staff,
    keywords: ['generate forensic report', 'download report', 'verify report', 'report pdf', 'forensic reports', 'report kaise banaye', 'فارنزک رپورٹ', 'رپورٹ تیار'],
    answer: 'Open Forensic reports in the case. A case needs at least one and at most 50 evidence items to generate a report here. Add an optional title and summary and choose whether to include parsed message excerpts. Generate the report, then use Verify report or Download report PDF.',
    links: staffCases,
  },
  {
    id: 'admin-overview', question: 'What is on the administrator dashboard?',
    roles: ['admin'],
    keywords: ['admin dashboard', 'overview statistics', 'assignment coverage', 'stats', 'admin overview', 'اعداد و شمار', 'ایڈمن ڈیش بورڈ'],
    answer: 'Overview shows totals, case status and priority charts, account roles, evidence integrity, failed sign-ins, recent audit activity, and case assignment coverage.',
    links: { admin: ['Administrator overview', '/workspace/admin'] },
  },
  {
    id: 'accounts', question: 'How do I manage users and investigators?',
    roles: ['admin'],
    keywords: ['create investigator', 'manage users', 'create user', 'user role', 'disable account', 'deactivate account', 'investigator account banana', 'صارف بنائیں', 'تفتیش کار اکاؤنٹ'],
    answer: 'Open Users or Investigators. Use the create-account action to add an eligible account. Search or filter the table, then open an account to review its details and change eligible access settings. Role changes require the affected user to sign in again.',
    links: { admin: ['Users', '/workspace/admin/users'] },
  },
  {
    id: 'assignment', question: 'How do I assign an investigator?',
    roles: ['admin'],
    keywords: ['assign investigator', 'unassign investigator', 'replace investigator', 'investigator assignment', 'case assign karein', 'تفتیش کار مقرر', 'کیس تفویض کریں'],
    answer: 'Open an eligible case under Cases and find Investigator assignments. Select an eligible active investigator and confirm. Use the actions in the assignment table to replace or remove an assignment when available.',
    links: staffCases,
  },
  {
    id: 'audit', question: 'How do I review audit logs?',
    roles: ['admin'],
    keywords: ['audit logs', 'audit trail', 'failed login attempts', 'actor id', 'system events', 'audit kaise dekhein', 'آڈٹ لاگز', 'آڈٹ ریکارڈ'],
    answer: 'Open Audit logs. Filter by activity, actor ID, resource type or ID, and date range. Open Details for a row to inspect the recorded action and full authorized identifiers. Overview also shows recent activity.',
    links: { admin: ['Audit logs', '/workspace/admin/audit'] },
  },
  {
    id: 'credentials', question: 'How do I change my administrator email or password?',
    roles: ['admin'],
    keywords: ['change password', 'change email', 'edit profile', 'admin credentials', 'password badlein', 'email tabdeel karein', 'پاس ورڈ تبدیل کریں', 'ای میل بدلیں'],
    answer: 'Open Administrator profile, edit your name or email, or enter and confirm a new password. Email or password changes require your current password and confirmation. Saving changed credentials ends administrator sessions and requires sign-in with the updated credentials.',
    links: { admin: ['Administrator profile', '/workspace/admin/profile'] },
  },
]

const recommendations: Record<Audience, string[]> = {
  public: ['overview', 'login', 'complaint', 'privacy'],
  complainant: ['complaint', 'attachments', 'tracking', 'custody'],
  investigator: ['assigned', 'integrity', 'timeline', 'reports'],
  admin: ['accounts', 'assignment', 'audit', 'credentials'],
}

function visible(topic: HelpTopic, role: Audience) {
  return !topic.roles || topic.roles.includes(role)
}

export function suggestedTopics(role: Audience) {
  return recommendations[role].flatMap(id => topics.filter(topic => topic.id === id && visible(topic, role)))
}

const ignored = new Set('a an the i my to do how can is of in for me what where are ka ki ke ko hai hain mein main kaise kaisay kya karun karen karein کریں کیسے کیا ہے کی کا کے میں'.split(' '))

function words(value: string) {
  return value.normalize('NFKC').toLowerCase().replace(/\p{M}/gu, '')
    .replaceAll('ي', 'ی').replaceAll('ك', 'ک').replaceAll('ه', 'ہ')
    .split(/[^\p{L}\p{N}]+/u).filter(word => word && !ignored.has(word))
}

// Match one insertion, deletion, replacement or adjacent transposition in a substantial word.
function closeWord(a: string, b: string): boolean {
  if (a.length > b.length) return closeWord(b, a)
  if (a.length < 4 || b.length - a.length > 1) return false
  let index = 0
  while (index < a.length && a[index] === b[index]) index++
  if (a.length < b.length) return a.slice(index) === b.slice(index + 1)
  if (a.slice(index + 1) === b.slice(index + 1)) return true
  return a[index] === b[index + 1] && a[index + 1] === b[index] && a.slice(index + 2) === b.slice(index + 2)
}

const entries = topics.map(topic => ({
  topic,
  phrases: [topic.question, ...topic.keywords].map(words).filter(phrase => phrase.length > 0),
}))

export function findTopic(question: string, role: Audience): HelpTopic | undefined {
  const normalized = words(question)
  const query = [...new Set(normalized)]
  if (!query.length) return
  const joined = ` ${normalized.join(' ')} `
  const ranked = entries.filter(({ topic }) => visible(topic, role)).map(({ topic, phrases }) => {
    let best = 0
    for (const phrase of phrases) {
      const exact = phrase.filter(word => query.includes(word)).length
      const fuzzy = phrase.filter(word => !query.includes(word) && query.some(input => closeWord(input, word))).length
      if (exact + fuzzy !== phrase.length) continue
      if (phrase.length === 1 && fuzzy && query.length !== 1) continue
      const contiguous = joined.includes(` ${phrase.join(' ')} `)
      best = Math.max(best, exact * 3 + fuzzy * 1.75 + (contiguous ? 1 : 0))
    }
    return { topic, best }
  }).sort((a, b) => b.best - a.best)
  const [first, second] = ranked
  if (first?.best && first.best > (second?.best ?? 0)) return first.topic
}
