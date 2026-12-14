import * as Dialog from '@radix-ui/react-dialog'
import {
  ArrowUpRight, ChevronRight, ClipboardList, FilePlus2, FolderOpen, LayoutGrid, LogOut, Menu, Shield, UserRound, UsersRound, X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Tooltip, TooltipProvider } from '../../components/ui/Overlays'
import { ProjectLogo } from '../../components/ui/ProjectLogo'
import { Badge } from '../../components/ui/Surfaces'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'
import { adminRoot } from '../admin/admin-api'
import { workspacePath } from '../auth/auth-api'
import type { CurrentUser, UserRole } from '../auth/auth-api'
import { caseRoot } from '../complainant/cases-api'
import { investigationRoot } from '../investigator/investigation-api'
import { ForensicAssistant } from '../support/ForensicAssistant'
import { WorkspaceOverview } from './WorkspaceOverview'
import { workspaceRoles } from './workspace-roles'

interface NavigationItem {
  to: string
  label: string
  Icon: LucideIcon
  end?: boolean
}

const roleNavigation: Record<UserRole, NavigationItem[]> = {
  complainant: [
    { to: caseRoot, label: 'My cases', Icon: FolderOpen, end: true },
    { to: `${caseRoot}/new`, label: 'New complaint', Icon: FilePlus2 },
    { to: '/workspace/complainant/profile', label: 'Profile', Icon: UserRound },
  ],
  investigator: [
    { to: investigationRoot, label: 'Assigned cases', Icon: FolderOpen },
    { to: '/workspace/investigator/profile', label: 'Profile', Icon: UserRound },
  ],
  admin: [
    { to: `${adminRoot}/users`, label: 'Users', Icon: UsersRound },
    { to: `${adminRoot}/investigators`, label: 'Investigators', Icon: Shield },
    { to: `${adminRoot}/cases`, label: 'Cases', Icon: FolderOpen },
    { to: `${adminRoot}/audit`, label: 'Audit logs', Icon: ClipboardList },
    { to: `${adminRoot}/profile`, label: 'Profile', Icon: UserRound },
  ],
}

function WorkspaceNavigation({ role, collapsed = false, onNavigate }: {
  role: UserRole
  collapsed?: boolean
  onNavigate?: () => void
}) {
  const items = [{ to: workspacePath(role), label: 'Overview', Icon: LayoutGrid, end: true }, ...roleNavigation[role]]
  const publicLink = <Link to="/" className="workspace-navigation__public" onClick={onNavigate}>
    <ArrowUpRight size={19} aria-hidden="true" />
    <span>Public site</span>
  </Link>

  return (
    <div className="workspace-navigation">
      <nav aria-label="Workspace navigation">
        {items.map(({ to, label, Icon, end }) => {
          const link = <NavLink key={to} to={to} end={end} onClick={onNavigate}
            className={label === 'Profile' ? 'workspace-navigation__profile' : undefined}>
            <Icon size={19} aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
          return collapsed ? <Tooltip key={to} side="right" content={label}>{link}</Tooltip> : link
        })}
      </nav>
      {collapsed ? <Tooltip side="right" content="Public site">{publicLink}</Tooltip> : publicLink}
    </div>
  )
}

function MobileNavigation({ role }: { role: UserRole }) {
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 48rem)')
    const closeOnDesktop = (event: MediaQueryListEvent) => {
      if (event.matches) setOpen(false)
    }
    desktop.addEventListener('change', closeOnDesktop)
    return () => desktop.removeEventListener('change', closeOnDesktop)
  }, [])

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button className="workspace-menu-trigger" variant="secondary" size="icon" aria-label="Open workspace menu">
          <Menu size={20} aria-hidden="true" />
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="ui-overlay" />
        <Dialog.Content className="workspace-drawer" aria-describedby={undefined}>
          <div className="workspace-drawer__header">
            <Dialog.Title>Workspace menu</Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close workspace menu">
                <X size={20} aria-hidden="true" />
              </Button>
            </Dialog.Close>
          </div>
          <WorkspaceNavigation role={role} onNavigate={() => setOpen(false)} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

interface WorkspaceLayoutProps {
  user: CurrentUser
  theme: Theme
  onThemeChange: (theme: Theme) => void
  signOut: () => Promise<void>
  section?: string
  children?: ReactNode
}

const sidebarPreferenceKey = 'chfs-workspace-sidebar'

function readSidebarPreference() {
  try {
    return window.localStorage.getItem(sidebarPreferenceKey) === 'collapsed'
  } catch {
    return false
  }
}

export function WorkspaceLayout({ user, theme, onThemeChange, signOut, section, children }: WorkspaceLayoutProps) {
  const [collapsed, setCollapsed] = useState(readSidebarPreference)
  const { pathname } = useLocation()
  const previousPath = useRef(pathname)
  const main = useRef<HTMLElement>(null)
  useEffect(() => {
    try {
      window.localStorage.setItem(sidebarPreferenceKey, collapsed ? 'collapsed' : 'expanded')
    } catch {
      // The sidebar can still be toggled when browser storage is unavailable.
    }
  }, [collapsed])
  useLayoutEffect(() => {
    if (previousPath.current === pathname) return
    previousPath.current = pathname
    window.scrollTo({ top: 0, behavior: 'instant' })
    // Radix restores the drawer trigger on close before focus moves to the next screen.
    const frame = requestAnimationFrame(() => main.current?.focus({ preventScroll: true }))
    return () => cancelAnimationFrame(frame)
  }, [pathname])
  const label = workspaceRoles[user.role].label
  const toggleLabel = collapsed ? 'Expand Sidebar' : 'Collapse Sidebar'

  return (
    <div className="workspace-shell" data-role={user.role} data-sidebar={collapsed ? 'collapsed' : 'expanded'}>
      <a className="skip-link" href="#workspace-content">Skip to workspace content</a>
      <aside className="workspace-sidebar" id="workspace-sidebar">
        <div className="workspace-sidebar__scroll">
          <TooltipProvider>
            <div className="workspace-brand">
              {!collapsed && <ProjectLogo />}
              <span className="workspace-brand__text">Digital Forensics<small>{label}</small></span>
              <Tooltip side="right" content={toggleLabel}>
                <Button
                  className={collapsed ? 'workspace-collapse workspace-collapse--logo' : 'workspace-collapse'}
                  variant="ghost"
                  size="icon"
                  aria-controls="workspace-sidebar"
                  aria-expanded={!collapsed}
                  aria-label={toggleLabel}
                  onClick={() => setCollapsed(value => !value)}
                >
                  {collapsed ? <ProjectLogo /> : <svg viewBox="0 0 18 18" width="16" height="16" fill="none" stroke="currentColor"
                    strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <path d="M4 4v10" />
                    <path d="m11.5 6-3.5 3 3.5 3" />
                  </svg>}
                </Button>
              </Tooltip>
            </div>
            <WorkspaceNavigation role={user.role} collapsed={collapsed} />
          </TooltipProvider>
        </div>
      </aside>

      <div className="workspace-body">
        <header className="workspace-header">
          <div className="workspace-header__location">
            <MobileNavigation role={user.role} />
            <nav className="workspace-breadcrumb" aria-label="Breadcrumb">
              <ol>
                <li>{label}</li>
                <li><ChevronRight size={15} aria-hidden="true" /><span aria-current="page">{section ?? 'Overview'}</span></li>
              </ol>
            </nav>
          </div>

          <div className="workspace-header__actions">
            <ThemeToggle theme={theme} onChange={onThemeChange} />
            <div className="workspace-header__account">
              <span className="workspace-avatar" aria-hidden="true">{Array.from(user.full_name.trim())[0]?.toUpperCase()}</span>
              <span className="workspace-header__name">{user.full_name}</span>
              <Badge>{label}</Badge>
            </div>
            <Button variant="secondary" className="workspace-logout" aria-label="Logout" onClick={() => void signOut()}>
              <LogOut size={17} aria-hidden="true" />
              <span>Logout</span>
            </Button>
          </div>
        </header>

        <main ref={main} className="workspace-main" id="workspace-content" tabIndex={-1}>
          {children ? <div className="case-workspace">{children}</div> : <WorkspaceOverview user={user} />}
        </main>
      </div>
      <ForensicAssistant key={user.role} role={user.role} />
    </div>
  )
}
