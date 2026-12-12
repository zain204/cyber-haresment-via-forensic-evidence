import process from 'node:process'
import { randomUUID } from 'node:crypto'
import { expect, test } from '@playwright/test'

test.skip(process.env.CHFS_AUTH_E2E !== '1', 'Run against a verified disposable backend database.')

const account = () => ({
  fullName: 'Synthetic Complainant',
  email: `case-${randomUUID()}@example.org`,
  password: `Synthetic-${randomUUID()}`,
})

async function signIn(page, credentials) {
  await page.getByRole('textbox', { name: 'Email address' }).fill(credentials.email)
  await page.getByLabel('Password', { exact: true }).fill(credentials.password)
  await page.getByRole('button', { name: 'Login', exact: true }).click()
}

test('registers a complainant, validates credentials, refreshes and revokes the browser session', async ({ page, context }) => {
  test.setTimeout(60_000)
  const profile = account()
  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.name))
  await page.goto('/workspace/admin')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Sign in to access the workspace.')).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Workspace navigation' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Register', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Create an account' })).toBeVisible()
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page.getByRole('alert')).toHaveText('Review the highlighted fields.')
  await expect(page.getByRole('textbox', { name: 'Full name' })).toBeFocused()

  await page.getByRole('textbox', { name: 'Full name' }).fill(profile.fullName)
  await page.getByRole('textbox', { name: 'Email address' }).fill(profile.email)
  await page.getByLabel('Password', { exact: true }).fill(profile.password)
  await page.getByRole('button', { name: 'Show password' }).click()
  await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('type', 'text')
  await page.getByRole('button', { name: 'Hide password' }).click()
  await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('type', 'password')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Your account is ready. Sign in to continue.')).toBeVisible()

  await signIn(page, { ...profile, password: 'IncorrectSyntheticPassword1' })
  await expect(page.getByRole('alert')).toHaveText('The email address or password was incorrect.')
  const signedIn = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login') && response.ok())
  await signIn(page, profile)
  const tokenBody = await (await signedIn).json()
  expect('refresh_token' in tokenBody).toBe(false)
  await expect(page).toHaveURL(/\/workspace\/complainant$/)
  await expect(page.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Personal cases' })).toBeVisible()

  await page.goto('/workspace/admin/audit')
  await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Workspace navigation' })).toHaveCount(0)
  await page.getByRole('link', { name: 'Open your workspace' }).click()
  const firstCookie = (await context.cookies()).find(cookie => cookie.name === '__Host-chfs-refresh')
  expect(firstCookie).toMatchObject({ httpOnly: true, secure: true, sameSite: 'Strict', path: '/' })
  const otherTab = await context.newPage()
  await Promise.all([page.reload(), otherTab.goto('/workspace/complainant')])
  await expect(page.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()
  await expect(otherTab.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()
  const newCookie = (await context.cookies()).find(cookie => cookie.name === '__Host-chfs-refresh')
  expect(Boolean(newCookie && newCookie.value !== firstCookie?.value)).toBe(true)
  const storage = await page.evaluate(() => [
    ...Object.keys(globalThis.localStorage), ...Object.keys(globalThis.sessionStorage),
  ])
  expect(storage.every(key => key === 'chfs-theme')).toBe(true)
  expect(await page.evaluate(() => globalThis.document.cookie.includes('__Host-chfs-refresh'))).toBe(false)

  await page.bringToFront()
  await page.getByRole('button', { name: 'Logout' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(otherTab).toHaveURL(/\/login$/)
  expect((await context.cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')).toBe(false)
  const revoked = await page.request.get('/api/v1/users/me', {
    headers: { Authorization: `Bearer ${tokenBody.access_token}` },
  })
  expect(revoked.status()).toBe(401)
  expect(pageErrors).toEqual([])
})

for (const [role, title, permission] of [
  ['admin', 'Administrator', 'User management'],
  ['investigator', 'Investigator', 'Assigned cases'],
]) {
  test(`redirects a synthetic ${title.toLowerCase()} to the correct workspace`, async ({ page }) => {
    test.setTimeout(60_000)
    const prefix = `CHFS_E2E_${role.toUpperCase()}`
    const email = process.env[`${prefix}_EMAIL`]
    const password = process.env[`${prefix}_PASSWORD`]
    test.skip(!email || !password, 'Synthetic role account not configured.')
    await page.goto('/login')
    await expect(page.getByRole('heading', { name: 'Login' })).toBeVisible()
    await signIn(page, { email, password })
    await expect(page).toHaveURL(new RegExp(`/workspace/${role}$`))
    await expect(page.getByRole('heading', { name: `${title} workspace` })).toBeVisible()
    await expect(page.getByRole('heading', { name: permission })).toBeVisible()
    await expect(page.getByRole('region', { name: 'Signed-in account' }).getByText(title, { exact: true })).toBeVisible()

    const navigation = page.getByRole('navigation', { name: 'Workspace navigation' })
    await expect(navigation.getByRole('link')).toHaveCount(1)
    await expect(navigation.getByRole('link', { name: 'Overview' })).toHaveAttribute('aria-current', 'page')
    await expect(page.getByRole('navigation', { name: 'Breadcrumb' }).getByText('Overview')).toBeVisible()
    await page.getByRole('link', { name: 'Skip to workspace content' }).press('Enter')
    await expect(page.getByRole('main')).toBeFocused()
    await page.getByRole('button', { name: 'Collapse workspace sidebar' }).press('Enter')
    await expect(page.getByRole('button', { name: 'Expand workspace sidebar' })).toHaveAttribute('aria-expanded', 'false')
    await expect(navigation.getByRole('link', { name: 'Overview' })).toHaveAccessibleName('Overview')
    await page.getByRole('button', { name: 'Expand workspace sidebar' }).press('Enter')
    await expect(page.getByRole('button', { name: 'Collapse workspace sidebar' })).toHaveAttribute('aria-expanded', 'true')

    if (role === 'investigator') {
      await page.goto('/workspace/admin')
      await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible()
      await expect(navigation).toHaveCount(0)
      await page.getByRole('link', { name: 'Open your workspace' }).click()
    }

    await page.goto(`/workspace/${role}/unavailable`)
    await expect(page.getByRole('heading', { name: 'Workspace page unavailable' })).toBeVisible()
    await page.getByRole('link', { name: 'Open your workspace' }).click()

    await page.setViewportSize({ width: 390, height: 844 })
    const openMenu = page.getByRole('button', { name: 'Open workspace menu' })
    await openMenu.press('Enter')
    const drawer = page.getByRole('dialog', { name: 'Workspace menu' })
    await expect(drawer).toBeVisible()
    await page.keyboard.press('Escape')
    await expect(openMenu).toBeFocused()
    await openMenu.press('Enter')
    await drawer.getByRole('link', { name: 'Overview' }).press('Enter')
    await expect(drawer).toBeHidden()
    await expect(openMenu).toBeFocused()

    for (const mode of ['light', 'dark']) {
      if (await page.locator('html').getAttribute('data-theme') !== mode) {
        await page.getByRole('button', { name: new RegExp(`Switch to ${mode} mode`, 'i') }).click()
      }
      await expect(page.locator('html')).toHaveAttribute('data-theme', mode)
      for (const width of [320, 768, 1440]) {
        await page.setViewportSize({ width, height: 900 })
        expect(await page.evaluate(() => globalThis.document.documentElement.scrollWidth > globalThis.innerWidth)).toBe(false)
      }
      await page.setViewportSize({ width: 390, height: 844 })
    }

    await page.getByRole('button', { name: 'Logout' }).click()
    await expect(page).toHaveURL(/\/login$/)
  })
}

test('returns to login when the session expires while a workspace is open', async ({ page, context }) => {
  test.setTimeout(60_000)
  const profile = account()
  const created = await page.request.post('/api/v1/auth/register', {
    data: { full_name: profile.fullName, email: profile.email, password: profile.password },
  })
  expect(created.status()).toBe(201)

  await page.clock.install()
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'Login' })).toBeVisible()
  const signedIn = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login') && response.ok())
  await signIn(page, profile)
  const { expires_in: expiresIn } = await (await signedIn).json()
  await expect(page.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()

  // Removing the cookie simulates browser expiry; FastAPI handles the real renewal request.
  await context.clearCookies({ name: '__Host-chfs-refresh' })
  const rejected = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/refresh') && response.status() === 401)
  await page.clock.fastForward((expiresIn + 5) * 1000)
  await rejected
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('navigation', { name: 'Workspace navigation' })).toHaveCount(0)
})

test('auth forms fit mobile and desktop widths in both themes', async ({ page }) => {
  await page.goto('/register')
  await expect(page.getByRole('heading', { name: 'Create an account' })).toBeVisible()
  for (const mode of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== mode) {
      await page.getByRole('button', { name: new RegExp(`Switch to ${mode} mode`, 'i') }).click()
    }
    await expect(page.locator('html')).toHaveAttribute('data-theme', mode)
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      expect(await page.evaluate(() => globalThis.document.documentElement.scrollWidth > globalThis.innerWidth)).toBe(false)
    }
  }
})
