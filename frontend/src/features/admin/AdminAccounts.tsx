import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Reference } from '../../components/ui/Reference'
import { Button } from '../../components/ui/Button'
import { EmptyState } from '../../components/ui/Feedback'
import { Input, Select } from '../../components/ui/Fields'
import { Dialog } from '../../components/ui/Overlays'
import { Badge, Card, Table } from '../../components/ui/Surfaces'
import { AuthApiError } from '../auth/auth-api'
import type { CurrentUser, UserRole } from '../auth/auth-api'
import { formatCaseDate, statuses } from '../complainant/cases-api'
import { useCaseMutation, useCaseResource } from '../complainant/useCaseResource'
import { AdminPagination, AdminResult, adminPageSize } from './AdminControls'
import { adminRoot, assignmentSummaryLimit, createAccount, listAccounts, recentAssignmentRows, roles, updateAccount } from './admin-api'
import type { Account } from './admin-api'

function RoleOptions({ includeAdmin = false }: { includeAdmin?: boolean }) {
  return <>{Object.entries(roles).filter(([value]) => includeAdmin || value !== 'admin')
    .map(([value, label]) => <option value={value} key={value}>{label}</option>)}</>
}

function AccountDialog({ account, investigator, onSaved }: {
  account?: Account; investigator?: boolean; onSaved: (account: Account) => void
}) {
  const [open, setOpen] = useState(false)
  const { busy, error, setError, submit } = useCaseMutation()

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const values = new FormData(form)
    const role = (values.get('role') ?? (investigator ? 'investigator' : 'complainant')) as UserRole
    if (!Object.hasOwn(roles, role)) return setError('Select a valid account role.')
    let result: Account | undefined
    if (account) {
      const status = values.get('active')
      if (status !== 'active' && status !== 'inactive') return setError('Select a valid account status.')
      const active = status === 'active'
      const input = { ...(role !== account.role ? { role } : {}), ...(active !== account.is_active ? { is_active: active } : {}) }
      if (!Object.keys(input).length) return setError('Choose a different role or account status.')
      result = await submit((token, signal) => updateAccount(token, account.id, input, signal),
        'The change could not be confirmed. Reopen the account details before retrying.')
    } else {
      const password = String(values.get('password') ?? '')
      const full_name = String(values.get('full_name') ?? '').trim()
      if ([...full_name].length < 2) return setError('Enter a name with at least two characters.')
      if ([...password].length < 8 || new TextEncoder().encode(password).length > 72 || !/[a-z]/i.test(password) || !/\p{Nd}/u.test(password)) {
        const control = form.elements.namedItem('password')
        if (control instanceof HTMLElement) control.focus()
        return setError('Use 8 or more characters including a letter and a number, with a maximum of 72 bytes.')
      }
      result = await submit((token, signal) => createAccount(token, {
        full_name, password, role,
        email: String(values.get('email') ?? '').trim(),
        phone: String(values.get('phone') ?? '').trim() || null,
      }, signal), 'Account creation could not be confirmed. Check the account list before retrying.',
      failure => failure instanceof AuthApiError && failure.status === 409
        ? 'An account already exists for that email address.' : undefined)
      const control = form.elements.namedItem('password')
      if (control instanceof HTMLInputElement) control.value = ''
    }
    if (result) { setOpen(false); onSaved(result) }
  }

  const title = account ? 'Manage account access' : (investigator ? 'Create investigator' : 'Create account')
  return <Dialog title={title} open={open} onOpenChange={value => {
    if (!busy) { setError(''); setOpen(value) }
  }} trigger={<Button>{title}</Button>}
    description={account
      ? `Changes apply to ${account.full_name}. Deactivation and role changes revoke existing sessions. An active account must sign in again after a role change.`
      : 'Review the selected role before confirming. The account will be active immediately.'}>
    <form className="case-form" onSubmit={event => void save(event)} aria-busy={busy}>
      {!account && <>
        <Input label="Full name" name="full_name" minLength={2} maxLength={150} required />
        <Input label="Email address" name="email" type="email" maxLength={255} required />
        <Input label="Phone (optional)" name="phone" type="tel" maxLength={30} />
        <Input label="Initial password" name="password" type="password" autoComplete="new-password" required
          description="At least 8 characters with a letter and a number. Maximum 72 bytes." />
      </>}
      {!investigator
        ? <Select label="Account role" name="role" defaultValue={account?.role ?? 'complainant'}><RoleOptions /></Select>
        : <p>Role: Investigator</p>}
      {account && <Select label="Account status" name="active" defaultValue={account.is_active ? 'active' : 'inactive'}>
        <option value="active">Active</option><option value="inactive">Inactive</option>
      </Select>}
      {error && <p className="auth-notice" data-tone="error" role="alert">{error}</p>}
      <div className="investigation-actions">
        <Button variant="secondary" disabled={busy} onClick={() => setOpen(false)}>Cancel</Button>
        <Button type="submit" disabled={busy}>{busy ? 'Saving…' : (account ? 'Confirm access changes' : 'Confirm account creation')}</Button>
      </div>
    </form>
  </Dialog>
}

export function AdminAccounts({ investigators = false }: { investigators?: boolean }) {
  const resource = useCaseResource(listAccounts)
  const [search, setSearch] = useState('')
  const [role, setRole] = useState('')
  const [status, setStatus] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(0)
  const [notice, setNotice] = useState('')
  const base = `${adminRoot}/${investigators ? 'investigators' : 'users'}`
  return <>
    <header className="case-heading"><div><h1>{investigators ? 'Investigators' : 'User management'}</h1>
      <p>{investigators ? 'Review investigator accounts and their assigned workload.' : 'Review registered accounts and manage authorized access.'}</p></div>
      <AccountDialog investigator={investigators} onSaved={() => { setNotice('Account created.'); resource.reload() }} />
    </header>
    {notice && <p className="auth-notice" role="status">{notice}</p>}
    <div className="case-filters investigation-filters">
      <Input label="Search accounts" type="search" value={search} onChange={event => { setSearch(event.target.value); setPage(0) }} />
      {!investigators && <Select label="Role" value={role} onChange={event => { setRole(event.target.value); setPage(0) }}>
        <option value="">All roles</option><RoleOptions includeAdmin />
      </Select>}
      <Select label="Account status" value={status} onChange={event => { setStatus(event.target.value); setPage(0) }}>
        <option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option>
      </Select>
      <Select label="Sort accounts" value={sort} onChange={event => { setSort(event.target.value); setPage(0) }}>
        <option value="newest">Newest first</option><option value="name">Name A–Z</option>
      </Select>
    </div>
    <AdminResult resource={resource} label="accounts">{users => {
      const term = search.trim().toLowerCase()
      const matches = users.filter(user => (!investigators || user.role === 'investigator') && (!role || user.role === role)
        && (!status || user.is_active === (status === 'active'))
        && `${user.full_name} ${user.email} ${user.id}`.toLowerCase().includes(term))
        .sort((a, b) => sort === 'name' ? a.full_name.localeCompare(b.full_name) : Date.parse(b.created_at) - Date.parse(a.created_at))
      const current = Math.min(page, Math.max(0, Math.ceil(matches.length / adminPageSize) - 1))
      return matches.length ? <>
        <Table caption={investigators ? 'Investigator accounts' : 'Registered accounts'}>
          <thead><tr><th scope="col">Account</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col">Registered</th></tr></thead>
          <tbody>{matches.slice(current * adminPageSize, (current + 1) * adminPageSize).map(user => (
            <tr key={user.id}><td><Link className="auth-link" to={`${base}/${user.id}`}>{user.full_name}</Link><small>{user.email}</small></td>
              <td>{roles[user.role]}</td><td><Badge tone={user.is_active ? 'success' : 'neutral'}>{user.is_active ? 'Active' : 'Inactive'}</Badge></td>
              <td>{formatCaseDate(user.created_at)}</td></tr>
          ))}</tbody>
        </Table>
        <AdminPagination page={current} total={matches.length} onPage={setPage} label="Account pagination" />
      </> : <EmptyState title="No matching accounts" description="Try a different search or filter." />
    }}</AdminResult>
  </>
}

function Workload({ id }: { id: string }) {
  const [show, setShow] = useState(false)
  return <Card className="case-panel">
    <h2>Assigned investigations</h2>
    <div><Button variant="secondary" aria-expanded={show} aria-controls="investigator-workload"
      onClick={() => setShow(value => !value)}>{show ? 'Hide workload' : 'Show workload'}</Button></div>
    <div id="investigator-workload" hidden={!show}>{show && <WorkloadDetails id={id} />}</div>
  </Card>
}

function WorkloadDetails({ id }: { id: string }) {
  const resource = useCaseResource(recentAssignmentRows)
  return <AdminResult resource={resource} label="assigned investigations">{data => {
    const cases = data.rows.filter(row => row.assignments.some(item => item.is_active && item.investigator_id === id)).map(row => row.record)
    const active = cases.filter(item => item.status === 'under_investigation').length
    const completed = cases.filter(item => item.status === 'resolved' || item.status === 'closed').length
    return <>
      {data.limited && <p>Workload shown for the {assignmentSummaryLimit} most recently submitted cases.</p>}
      <dl className="case-details"><dt>Pending</dt><dd>{cases.length - active - completed}</dd>
        <dt>Active</dt><dd>{active}</dd><dt>Resolved or closed</dt><dd>{completed}</dd></dl>
      {cases.length
        ? <ul className="case-activity">{cases.map(item => <li key={item.id}><Link className="auth-link" to={`${adminRoot}/cases/${item.id}`}>{item.title}</Link>
          <span>{statuses[item.status]}</span></li>)}</ul>
        : <p>No active assignments in the cases reviewed.</p>}
    </>
  }}</AdminResult>
}

export function AdminAccountDetails({ id, current, investigators }: { id: string; current: CurrentUser; investigators: boolean }) {
  const resource = useCaseResource(listAccounts)
  const [notice, setNotice] = useState('')
  const navigate = useNavigate()
  return <>
    <Link className="auth-link" to={`${adminRoot}/${investigators ? 'investigators' : 'users'}`}>Back to accounts</Link>
    <AdminResult resource={resource} label="account details">{users => {
      const user = users.find(item => item.id === id && (!investigators || item.role === 'investigator'))
      if (!user) return <EmptyState title="Account unavailable" description="Return to the account list to find the current record." />
      return <>
        <header className="case-heading"><div><h1>{user.full_name}</h1><p>{roles[user.role]} account</p></div>
          {user.id !== current.id && user.role !== 'admin' && <AccountDialog account={user}
            onSaved={updated => {
              if (investigators && updated.role !== 'investigator') {
                void navigate(`${adminRoot}/users/${id}`, { replace: true })
              } else {
                setNotice('Account access updated.')
                resource.reload()
              }
            }} />}
        </header>
        {notice && <p className="auth-notice" role="status">{notice}</p>}
        <Card className="case-panel"><h2>Account information</h2>
          <dl className="case-details"><dt>Account ID</dt><dd><Reference value={user.id} /></dd><dt>Email</dt><dd>{user.email}</dd>
            <dt>Phone</dt><dd>{user.phone || 'Not provided'}</dd><dt>Role</dt><dd>{roles[user.role]}</dd>
            <dt>Account status</dt><dd>{user.is_active ? 'Active' : 'Inactive'}</dd>
            <dt>Registered</dt><dd>{formatCaseDate(user.created_at)}</dd></dl>
          {user.id === current.id && <p>Use the profile screen to review your own account.</p>}
        </Card>
        {user.role === 'investigator' && <Workload id={id} />}
      </>
    }}</AdminResult>
  </>
}
