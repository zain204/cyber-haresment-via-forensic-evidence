import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { App } from './app/App'
import { applyTheme, getInitialTheme } from './theme/theme'
import './styles/base.css'
import './styles/components.css'
import './styles/landing.css'
import './styles/auth.css'
import './styles/workspace.css'
import './styles/cases.css'

const root = document.getElementById('root')

if (!root) {
  throw new Error('The application root element is missing.')
}

const theme = getInitialTheme()
applyTheme(theme)

createRoot(root).render(
  <StrictMode>
    <App initialTheme={theme} />
  </StrictMode>,
)
