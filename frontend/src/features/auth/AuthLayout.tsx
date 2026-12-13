import { Shield } from 'lucide-react'
import { Link, Outlet } from 'react-router-dom'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'
import { SessionFeedback } from './SessionFeedback'
import { useSession } from './session-context'

export function AuthLayout({ theme, onThemeChange }: { theme: Theme; onThemeChange: (theme: Theme) => void }) {
  const { state } = useSession()

  return (
    <div className="auth-screen">
      <header className="site-header">
        <div className="layout-width site-header__inner">
          <Link to="/" className="site-brand">
            <span className="site-brand__icon"><Shield size={20} aria-hidden="true" /></span>
            <span>Digital Forensics</span>
          </Link>
          <ThemeToggle theme={theme} onChange={onThemeChange} />
        </div>
      </header>
      <main className="layout-width auth-layout">
        <div className="auth-art" aria-hidden="true">
          <img src="/forensic-shield.webp" alt="" width="900" height="900" loading="lazy" decoding="async" />
        </div>
        <div className="auth-layout__content">
          {state.status === 'anonymous' || state.status === 'authenticated' ? <Outlet /> : <SessionFeedback />}
        </div>
      </main>
    </div>
  )
}
