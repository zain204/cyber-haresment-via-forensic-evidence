import { Component, lazy, Suspense, useState } from 'react'
import type { ReactNode } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { Button } from '../components/ui/Button'
import { ErrorState, LoadingIndicator } from '../components/ui/Feedback'
import { LandingPage } from '../features/landing/LandingPage'
import { ForensicAssistant } from '../features/support/ForensicAssistant'
import { applyTheme, saveTheme } from '../theme/theme'
import type { Theme } from '../theme/theme'

const AuthLayout = lazy(() => import('../features/auth/AuthLayout').then(module => ({ default: module.AuthLayout })))
const AuthPage = lazy(() => import('../features/auth/AuthPage').then(module => ({ default: module.AuthPage })))
const SessionProvider = lazy(() => import('../features/auth/SessionProvider').then(module => ({ default: module.SessionProvider })))
const WorkspaceAccess = lazy(() => import('../features/workspace/WorkspaceAccess').then(module => ({ default: module.WorkspaceAccess })))

class RouteErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() { return { failed: true } }

  render() {
    return this.state.failed
      ? <main className="layout-width route-feedback"><ErrorState title="Page unavailable"
        description="Reload the page to try again." action={<Button onClick={() => window.location.reload()}>Reload page</Button>} /></main>
      : this.props.children
  }
}

export function App({ initialTheme }: { initialTheme: Theme }) {
  const [theme, setTheme] = useState(initialTheme)

  function changeTheme(nextTheme: Theme) {
    applyTheme(nextTheme)
    saveTheme(nextTheme)
    setTheme(nextTheme)
  }

  return (
    <BrowserRouter>
      <RouteErrorBoundary>
        <Suspense fallback={<main className="layout-width route-feedback"><LoadingIndicator label="Loading page" /></main>}>
          <Routes>
            <Route path="/" element={<><LandingPage theme={theme} onThemeChange={changeTheme} /><ForensicAssistant /></>} />
            <Route element={<SessionProvider><Outlet /></SessionProvider>}>
              <Route element={<AuthLayout theme={theme} onThemeChange={changeTheme} />}>
                <Route path="/login" element={<AuthPage key="login" />} />
                <Route path="/register" element={<AuthPage key="register" registration />} />
              </Route>
              <Route path="/workspace/:role?/*" element={
                <WorkspaceAccess theme={theme} onThemeChange={changeTheme} />
              } />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </RouteErrorBoundary>
    </BrowserRouter>
  )
}
