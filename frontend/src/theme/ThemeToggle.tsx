import { Moon, Sun } from 'lucide-react'
import { Button } from '../components/ui/Button'
import type { Theme } from './theme'

interface ThemeToggleProps {
  theme: Theme
  onChange: (theme: Theme) => void
}

export function ThemeToggle({ theme, onChange }: ThemeToggleProps) {
  const nextTheme = theme === 'dark' ? 'light' : 'dark'
  const Icon = theme === 'dark' ? Moon : Sun
  const label = theme === 'dark' ? 'Dark mode' : 'Light mode'

  return (
    <Button
      variant="secondary"
      className="theme-toggle"
      aria-label={`${label} active. Switch to ${nextTheme} mode`}
      onClick={() => onChange(nextTheme)}
    >
      <Icon size={17} aria-hidden="true" />
      <span>{label}</span>
    </Button>
  )
}
