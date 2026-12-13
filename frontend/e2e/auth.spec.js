import process from 'node:process'
import { Buffer } from 'node:buffer'
import { randomUUID } from 'node:crypto'
import { URL } from 'node:url'
import { expect, test } from '@playwright/test'

test.skip(process.env.CHFS_AUTH_E2E !== '1', 'Run against a verified disposable backend database.')

const account = () => ({
  fullName: 'Synthetic Complainant',
  email: `case-${randomUUID()}@example.org`,
  password: `Synthetic-${randomUUID()}`,
})

async function signIn(page, credentials, submit = 'Secure Sign In') {
  await page.getByRole('textbox', { name: 'Email address' }).fill(credentials.email)
  await page.getByLabel('Password', { exact: true }).fill(credentials.password)
  await page.getByRole('button', { name: submit, exact: true }).click()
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
  await page.getByRole('button', { name: 'Show password' }).press('Enter')
  await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('type', 'text')
  await expect(page.getByRole('button', { name: 'Hide password' })).toBeFocused()
  await page.getByRole('button', { name: 'Hide password' }).click()
  await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('type', 'password')
  await page.getByRole('button', { name: 'Create account' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByText('Your account is ready. Sign in to continue.')).toBeVisible()

  await signIn(page, { ...profile, password: 'IncorrectSyntheticPassword1' })
  await expect(page.getByRole('alert')).toHaveText('Sign-in failed. Check your credentials and selected portal.')
  const signedIn = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login') && response.ok())
  await signIn(page, profile)
  const tokenBody = await (await signedIn).json()
  expect('refresh_token' in tokenBody).toBe(false)
  await expect(page).toHaveURL(/\/workspace\/complainant$/)
  await expect(page.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()
  await expect(page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'My cases' })).toBeVisible()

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

for (const [role, title, permission, label] of [
  ['admin', 'Administrator', 'Users', 'Admin'],
  ['investigator', 'Investigator', 'Assigned cases', 'Investigator'],
]) {
  test(`redirects a synthetic ${title.toLowerCase()} to the correct workspace`, async ({ page }) => {
    test.setTimeout(60_000)
    const prefix = `CHFS_E2E_${role.toUpperCase()}`
    const email = process.env[`${prefix}_EMAIL`]
    const password = process.env[`${prefix}_PASSWORD`]
    test.skip(!email || !password, 'Synthetic role account not configured.')
    await page.goto('/login')
    await page.getByText(label, { exact: true }).click()
    await expect(page.getByRole('heading', { name: `${title} Portal` })).toBeVisible()
    await signIn(page, { email, password }, `Secure ${label} Login`)
    await expect(page).toHaveURL(new RegExp(`/workspace/${role}$`))
    await expect(page.getByRole('heading', { name: `${title} workspace` })).toBeVisible()
    const navigation = page.getByRole('navigation', { name: 'Workspace navigation' })
    await expect(navigation.getByRole('link', { name: permission, exact: true })).toBeVisible()
    await navigation.getByRole('link', { name: 'Profile' }).click()
    await expect(page.getByRole('region', { name: 'Signed-in account' }).getByText(title, { exact: true })).toBeVisible()
    await navigation.getByRole('link', { name: 'Overview' }).click()
    await expect(navigation.getByRole('link')).toHaveCount(role === 'investigator' ? 3 : 6)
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
      for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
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
  await expect(page.getByRole('heading', { name: 'User Portal' })).toBeVisible()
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

test('rejects a mismatched portal without leaving a browser session', async ({ page, context }) => {
  const profile = account()
  const registered = await page.request.post('/api/v1/auth/register', {
    data: { full_name: profile.fullName, email: profile.email, password: profile.password },
  })
  expect(registered.status()).toBe(201)

  await page.goto('/login?portal=admin')
  const rejected = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login'))
  await signIn(page, profile, 'Secure Admin Login')
  const response = await rejected
  expect(response.status()).toBe(401)
  expect(await response.headerValue('set-cookie')).toBeNull()
  expect(await response.json()).not.toHaveProperty('access_token')
  await expect(page.getByRole('alert')).toHaveText('Sign-in failed. Check your credentials and selected portal.')
  expect((await context.cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')).toBe(false)

  await page.reload()
  await expect(page.getByRole('heading', { name: 'Administrator Portal' })).toBeVisible()
  await page.goto('/workspace/admin')
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'User Portal' })).toBeVisible()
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
    for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      expect(await page.evaluate(() => globalThis.document.documentElement.scrollWidth > globalThis.innerWidth)).toBe(false)
    }
  }
})

test('creates a case, finds it, submits evidence, and denies access to another complainant', async ({ page, browser }) => {
  test.setTimeout(90000)
  const profile = account()
  const other = account()
  const root = '/workspace/complainant'
  const title = 'Synthetic unwanted messages'
  const content = 'Synthetic evidence for an isolated browser test.'
  const errors = []
  page.on('pageerror', error => errors.push(error.name))
  page.on('console', message => {
    if (message.type() === 'error' && !/Failed to load resource.*\b(401|404|409)\b/.test(message.text())) {
      errors.push('Unexpected console error')
    }
  })
  for (const user of [profile, other]) {
    const response = await page.request.post('/api/v1/auth/register', {
      data: { full_name: user.fullName, email: user.email, password: user.password },
    })
    expect(response.status()).toBe(201)
  }

  await page.goto('/login')
  await expect(page.getByRole('heading', { name: 'User Portal' })).toBeVisible()
  const signedIn = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login') && response.ok())
  await signIn(page, profile)
  const { access_token: token } = await (await signedIn).json()
  await expect(page.getByRole('heading', { name: 'Complainant workspace' })).toBeVisible()
  await expect(page.getByText('No cases yet')).toBeVisible()
  await page.getByRole('link', { name: 'Submit a complaint' }).click()
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page.getByLabel('Complaint title')).toBeFocused()
  await page.getByLabel('Complaint title').fill('🧪'.repeat(3))
  await page.getByLabel('Description', { exact: true }).fill('Synthetic Unicode complaint.')
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  await expect(page.getByText('Enter a title between 5 and 200 characters.')).toBeVisible()
  await page.getByLabel('Complaint title').fill(title)
  const unicodeDescription = '🧪'.repeat(2501)
  await page.getByLabel('Description', { exact: true }).fill(unicodeDescription)
  await expect(page.getByLabel('Description', { exact: true })).toHaveValue(unicodeDescription)
  const submitted = page.waitForResponse(response => response.url().endsWith('/api/v1/cases') && response.request().method() === 'POST')
  await page.getByRole('button', { name: 'Submit complaint' }).click()
  expect((await (await submitted).json()).description).toBe(unicodeDescription)
  await expect(page.getByRole('heading', { name: title })).toBeVisible()
  await expect(page.getByText('Complaint submitted successfully.')).toBeVisible()
  const caseUrl = page.url()
  await page.getByLabel('Source platform').selectOption('whatsapp')
  await page.getByRole('button', { name: 'Upload evidence', exact: true }).click()
  await expect(page.getByText('Choose a non-empty evidence file.')).toBeVisible()
  const file = { name: 'synthetic.txt', mimeType: 'text/plain', buffer: Buffer.from(content) }
  await page.getByLabel('Evidence file').setInputFiles(file)
  await page.getByRole('button', { name: 'Upload evidence', exact: true }).click()
  await expect(page.getByText('Evidence uploaded successfully.')).toBeVisible()
  await expect(page.getByText('synthetic.txt', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'View custody history' }).click()
  await expect(page.getByText('uploaded', { exact: true })).toBeVisible()
  await page.getByLabel('Evidence file').setInputFiles(file)
  await page.getByLabel('Source platform').selectOption('whatsapp')
  await page.getByRole('button', { name: 'Upload evidence', exact: true }).click()
  await expect(page.getByRole('alert')).toHaveText('The submission conflicts with the current case or an existing file.')

  for (let index = 1; index <= 10; index += 1) {
    const created = await page.request.post('/api/v1/cases', {
      headers: { Authorization: `Bearer ${token}` },
      data: { title: `Pagination sample ${index}`, description: 'Synthetic case for pagination coverage.' },
    })
    expect(created.status()).toBe(201)
  }
  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'My cases' }).click()
  await expect(page.getByText('1–10 of 11')).toBeVisible()
  await page.getByRole('button', { name: 'Next', exact: true }).click()
  await expect(page.getByText('11–11 of 11')).toBeVisible()
  await expect(page.getByRole('link', { name: title })).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search cases' }).fill('not present')
  await expect(page.getByText('No matching cases')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search cases' }).fill('synthetic')
  await page.getByLabel('Status', { exact: true }).selectOption('submitted')
  await expect(page.getByRole('link', { name: title })).toBeVisible()
  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Profile' }).click()
  await expect(page.getByRole('heading', { name: 'Account profile' })).toBeVisible()
  await expect(page.getByText(profile.email, { exact: true })).toBeVisible()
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

  const otherContext = await browser.newContext()
  try {
    const stranger = await otherContext.newPage()
    await stranger.goto(new URL('/login', caseUrl).href)
    await expect(stranger.getByRole('heading', { name: 'User Portal' })).toBeVisible()
    await signIn(stranger, other)
    await expect(stranger).toHaveURL(new RegExp(`${root}$`))
    await stranger.goto(caseUrl)
    await expect(stranger.getByText('This record is unavailable to your account.')).toBeVisible()
    await expect(stranger.getByText('synthetic.txt', { exact: true })).toHaveCount(0)
  } finally {
    await otherContext.close()
  }
  await page.getByRole('button', { name: 'Logout' }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect(errors).toEqual([])
})
