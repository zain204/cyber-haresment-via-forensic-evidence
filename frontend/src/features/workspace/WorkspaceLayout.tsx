import * as Dialog from '@radix-ui/react-dialog'
import {
  ArrowUpRight, ChevronRight, LayoutGrid, LogOut, Menu, PanelLeftClose, PanelLeftOpen, Shield, X,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { Button } from '../../components/ui/Button'
import { Badge } from '../../components/ui/Surfaces'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'
import { workspacePath } from '../auth/auth-api'
import type { CurrentUser, UserRole } from '../auth/auth-api'
import { WorkspaceOverview } from './WorkspaceOverview'
import { workspaceRoles } from './workspace-roles'

function WorkspaceNavigation({ role, onNavigate }: { role: UserRole; onNavigate?: () => void }) {
  return (
    <div className="workspace-navigation">
      <nav aria-label="Workspace navigation">
        <NavLink to={workspacePath(role)} end onClick={onNavigate} title="Overview">
          <LayoutGrid size={19} aria-hidden="true" />
          <span>Overview</span>
        </NavLink>
      </nav>
      <Link to="/" className="workspace-navigation__public" onClick={onNavigate} title="Public site">
        <ArrowUpRight size={19} aria-hidden="true" />
        <span>Public site</span>
      </Link>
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
}

export function WorkspaceLayout({ user, theme, onThemeChange, signOut }: WorkspaceLayoutProps) {
  const [collapsed, setCollapsed] = useState(false)
  const label = workspaceRoles[user.role].label
  const CollapseIcon = collapsed ? PanelLeftOpen : PanelLeftClose

  return (
    <div className="workspace-shell" data-role={user.role} data-sidebar={collapsed ? 'collapsed' : 'expanded'}>
      <a className="skip-link" href="#workspace-content">Skip to workspace content</a>
      <aside className="workspace-sidebar" id="workspace-sidebar">
        <div className="workspace-brand">
          <span className="site-brand__icon"><Shield size={20} aria-hidden="true" /></span>
          <span className="workspace-brand__text">Digital Forensics</span>
        </div>
        <WorkspaceNavigation role={user.role} />
      </aside>

      <div className="workspace-body">
        <header className="workspace-header">
          <div className="workspace-header__location">
            <Button
              className="workspace-collapse"
              variant="ghost"
              size="icon"
              aria-controls="workspace-sidebar"
              aria-expanded={!collapsed}
              aria-label={collapsed ? 'Expand workspace sidebar' : 'Collapse workspace sidebar'}
              onClick={() => setCollapsed(!collapsed)}
            >
              <CollapseIcon size={21} aria-hidden="true" />
            </Button>
            <MobileNavigation role={user.role} />
            <nav className="workspace-breadcrumb" aria-label="Breadcrumb">
              <ol>
                <li>{label}</li>
                <li><ChevronRight size={15} aria-hidden="true" /><span aria-current="page">Overview</span></li>
              </ol>
            </nav>
          </div>

          <div className="workspace-header__actions">
            <ThemeToggle theme={theme} onChange={onThemeChange} />
            <div className="workspace-header__account">
              <span className="workspace-header__name">{user.full_name}</span>
              <Badge>{label}</Badge>
            </div>
            <Button variant="secondary" className="workspace-logout" aria-label="Logout" onClick={() => void signOut()}>
              <LogOut size={17} aria-hidden="true" />
              <span>Logout</span>
            </Button>
          </div>
        </header>

        <main className="workspace-main" id="workspace-content" tabIndex={-1}>
          <WorkspaceOverview user={user} />
        </main>
      </div>
    </div>
  )
}
