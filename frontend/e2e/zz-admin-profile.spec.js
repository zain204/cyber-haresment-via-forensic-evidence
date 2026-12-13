import { randomUUID } from 'node:crypto'
import { mkdir } from 'node:fs/promises'
import { join } from 'node:path'
import process from 'node:process'
import { setTimeout as delay } from 'node:timers/promises'
import { expect, test } from '@playwright/test'

test('edits the administrator profile and re-authenticates after changing credentials', async ({ page, context }) => {
  test.setTimeout(210_000)
  const email = process.env.CHFS_E2E_ADMIN_EMAIL
  const password = process.env.CHFS_E2E_ADMIN_PASSWORD
  test.skip(process.env.CHFS_AUTH_E2E !== '1' || !email || !password, 'Requires the verified disposable preview.')

  const nextEmail = `admin-update-${randomUUID()}@example.org`
  const nextPassword = `Synthetic9-${randomUUID()}`

  async function signIn(username, secret) {
    await page.getByLabel('Email address').fill(username)
    await page.getByLabel('Password', { exact: true }).fill(secret)
    const submit = async () => {
      const pending = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login'))
      await page.getByRole('button', { name: 'Secure Admin Login' }).click()
      return pending
    }
    let response = await submit()
    if (response.status() === 429) {
      const seconds = Number(response.headers()['retry-after'])
      expect(seconds).toBeGreaterThan(0)
      expect(seconds).toBeLessThanOrEqual(60)
      await delay(seconds * 1000 + 250)
      response = await submit()
    }
    expect(response.status()).toBe(200)
    await expect(page).toHaveURL(/\/workspace\/admin$/)
    return response.json()
  }

  await page.goto('/login?portal=admin')
  const initial = await signIn(email, password)
  const profileUrl = '/workspace/admin/profile'
  await page.goto(profileUrl)
  await expect(page.getByRole('heading', { name: 'Administrator profile' })).toBeVisible()
  const save = page.getByRole('button', { name: 'Save changes', exact: true })
  const screenshotDir = process.env.CHFS_PROFILE_SCREENSHOTS
  if (screenshotDir) await mkdir(screenshotDir, { recursive: true })
  for (const theme of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== theme) {
      await page.getByRole('button', { name: `Switch to ${theme} mode` }).click()
    }
    for (const [layout, width] of [['desktop', 1440], ['mobile', 390]]) {
      await page.setViewportSize({ width, height: 950 })
      await expect.poll(() => page.evaluate(() => globalThis.document.documentElement.scrollWidth)).toBe(width)
      if (screenshotDir) await page.screenshot({ path: join(screenshotDir, `administrator-profile-${layout}-${theme}.png`), fullPage: true, animations: 'disabled' })
    }
  }
  await page.setViewportSize({ width: 1440, height: 950 })
  await page.getByLabel('Full name', { exact: true }).fill('Synthetic Updated Administrator')
  await save.click()
  await expect(page.getByRole('status').filter({ hasText: 'Profile updated.' })).toBeVisible()
  await expect(page).toHaveURL(new RegExp(`${profileUrl}$`))
  await expect(page.getByRole('region', { name: 'Signed-in account' }).getByText('Synthetic Updated Administrator')).toBeVisible()

  const otherTab = await context.newPage()
  try {
    await otherTab.goto(profileUrl)
    await expect(otherTab.getByRole('heading', { name: 'Administrator profile' })).toBeVisible()
    await page.getByLabel('Email address').fill(nextEmail)
    await page.getByLabel('Current password', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Show current password' }).click()
    await expect(page.getByLabel('Current password', { exact: true })).toHaveAttribute('type', 'text')
    await page.getByRole('button', { name: 'Hide current password' }).click()
    await page.getByLabel('New password', { exact: true }).fill(nextPassword)
    await page.getByLabel('Confirm new password', { exact: true }).fill('DifferentSyntheticPassword9')
    await save.click()
    await expect(page.getByRole('alert')).toHaveText('Enter the same new password in both fields.')
    await page.getByLabel('Confirm new password', { exact: true }).fill(nextPassword)
    await save.click()
    const confirm = page.getByRole('button', { name: 'Confirm and sign out' })
    await expect(confirm).toBeFocused()
    await page.getByRole('button', { name: 'Cancel', exact: true }).click()
    await expect(page).toHaveURL(new RegExp(`${profileUrl}$`))
    await save.click()
    await confirm.click()
    await expect(page).toHaveURL(/\/login\?portal=admin$/)
    await expect(otherTab).toHaveURL(/\/login\?portal=admin$/)
    await expect(page.getByText('Credentials updated. Sign in with your updated credentials.')).toBeVisible()
    expect((await context.cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')).toBe(false)
    expect((await page.request.get('/api/v1/users/me', {
      headers: { Authorization: `Bearer ${initial.access_token}` },
    })).status()).toBe(401)
    await signIn(nextEmail, nextPassword)
    await page.getByRole('button', { name: 'Logout' }).click()
    await expect(page).toHaveURL(/\/login$/)
  } finally {
    await otherTab.close()
  }
})
