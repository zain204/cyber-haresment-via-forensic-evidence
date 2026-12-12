import { UserRound } from 'lucide-react'
import { Badge, Card } from '../../components/ui/Surfaces'
import type { CurrentUser } from '../auth/auth-api'
import { workspaceRoles } from './workspace-roles'

export function WorkspaceOverview({ user }: { user: CurrentUser }) {
  const { label, title, summary, permissions, icon: RoleIcon } = workspaceRoles[user.role]

  return (
    <>
      <section className="workspace-hero" aria-labelledby="workspace-title">
        <div className="workspace-hero__copy">
          <h1 id="workspace-title">{title}</h1>
          <p>{summary}</p>
        </div>
        <div className="workspace-hero__art" aria-hidden="true">
          <RoleIcon strokeWidth={1.35} />
        </div>
      </section>

      <div className="workspace-overview">
        <section className="workspace-permissions" aria-labelledby="permissions-title">
          <h2 id="permissions-title">Role permissions</h2>
          <p>These permissions describe the scope of your account. Case tools are planned for later releases.</p>
          <ul>
            {permissions.map(({ title: permissionTitle, description, icon: Icon }) => (
              <li key={permissionTitle}>
                <Card className="workspace-permission">
                  <span className="workspace-icon"><Icon size={20} aria-hidden="true" /></span>
                  <div>
                    <h3>{permissionTitle}</h3>
                    <p>{description}</p>
                  </div>
                </Card>
              </li>
            ))}
          </ul>
        </section>

        <section className="workspace-account-card" aria-labelledby="account-title">
          <Card className="workspace-account-card__content">
            <span className="workspace-icon"><UserRound size={21} aria-hidden="true" /></span>
            <div>
              <h2 id="account-title">Signed-in account</h2>
              <p>{user.full_name}</p>
            </div>
            <Badge>{label}</Badge>
          </Card>
        </section>
      </div>
    </>
  )
}
