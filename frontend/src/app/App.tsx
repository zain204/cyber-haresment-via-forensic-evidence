import { useState } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthLayout } from '../features/auth/AuthLayout'
import { AuthPage } from '../features/auth/AuthPage'
import { SessionProvider } from '../features/auth/SessionProvider'
import { LandingPage } from '../features/landing/LandingPage'
import { WorkspaceAccess } from '../features/workspace/WorkspaceAccess'
import { applyTheme, saveTheme } from '../theme/theme'
import type { Theme } from '../theme/theme'

export function App({ initialTheme }: { initialTheme: Theme }) {
  const [theme, setTheme] = useState(initialTheme)

  function changeTheme(nextTheme: Theme) {
    applyTheme(nextTheme)
    saveTheme(nextTheme)
    setTheme(nextTheme)
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage theme={theme} onThemeChange={changeTheme} />} />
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
    </BrowserRouter>
  )
}
