import { Menu, Shield } from 'lucide-react'
import { Button } from '../../components/ui/Button'
import { DropdownItem, DropdownMenu } from '../../components/ui/Overlays'
import { ThemeToggle } from '../../theme/ThemeToggle'
import type { Theme } from '../../theme/theme'

const navigation = [
  { href: '#about', label: 'About' },
  { href: '#features', label: 'Features' },
  { href: '#workflow', label: 'How it works' },
  { href: '#evidence-protection', label: 'Evidence' },
  { href: '#privacy', label: 'Privacy' },
]

interface LandingHeaderProps {
  theme: Theme
  onThemeChange: (theme: Theme) => void
}

export function LandingHeader({ theme, onThemeChange }: LandingHeaderProps) {
  return (
    <header className="site-header">
      <div className="layout-width site-header__inner">
        <a className="site-brand" href="#top">
          <span className="site-brand__icon"><Shield size={20} aria-hidden="true" /></span>
          <span>Digital Forensics</span>
        </a>
        <nav aria-label="Main navigation" className="site-nav">
          {navigation.map(({ href, label }) => <a key={href} href={href}>{label}</a>)}
        </nav>
        <div className="site-header__actions">
          <ThemeToggle theme={theme} onChange={onThemeChange} />
          <a className="ui-button header-login" data-variant="secondary" href="/login">Login</a>
          <nav aria-label="Mobile navigation" className="site-nav-mobile">
            <DropdownMenu trigger={
              <Button variant="secondary" size="icon" aria-label="Open navigation">
                <Menu size={19} aria-hidden="true" />
              </Button>
            }>
              {navigation.map(({ href, label }) => (
                <DropdownItem key={href} asChild>
                  <a href={href}>{label}</a>
                </DropdownItem>
              ))}
              <DropdownItem asChild><a href="/login">Login</a></DropdownItem>
              <DropdownItem asChild><a href="/register">Register</a></DropdownItem>
            </DropdownMenu>
          </nav>
        </div>
      </div>
    </header>
  )
}
