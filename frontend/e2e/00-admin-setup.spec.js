import process from 'node:process'
import { expect, test } from '@playwright/test'

test('provisions the only administrator through the website and rejects a second session', async ({ page, browser }) => {
  test.setTimeout(75_000)
  const key = process.env.CHFS_E2E_SETUP_KEY
  const email = process.env.CHFS_E2E_ADMIN_EMAIL
  const password = process.env.CHFS_E2E_ADMIN_PASSWORD
  test.skip(process.env.CHFS_AUTH_E2E !== '1' || !key || !email || !password, 'Requires a fresh isolated preview database and setup key.')

  await page.goto('/register?portal=admin')
  const create = page.getByRole('button', { name: 'Create Administrator Account' })
  await expect(create).toBeVisible()
  for (const theme of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== theme) {
      await page.getByRole('button', { name: `Switch to ${theme} mode` }).click()
    }
    for (const width of [320, 390, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      expect(await page.evaluate(() => globalThis.document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    }
  }

  await page.getByRole('textbox', { name: 'Full name' }).fill('Synthetic Central Administrator')
  await page.getByLabel('Email address').fill(email)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByLabel('Confirm password').fill('DifferentSyntheticPassword9')
  await page.getByLabel('One-time administrator setup key').fill(key)
  await create.click()
  await expect(page.getByRole('alert')).toHaveText('Enter the same password in both fields.')
  await page.getByLabel('Confirm password').fill(password)
  const created = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/admin-setup') && response.request().method() === 'POST')
  await create.click()
  expect((await created).status()).toBe(201)
  await expect(page).toHaveURL(/\/login\?portal=admin$/)
  await expect(page.getByText('Your account is ready. Sign in to continue.')).toBeVisible()
  expect((await page.context().cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')).toBe(false)

  await page.goto('/register?portal=admin')
  await expect(page.getByRole('heading', { name: 'Administrator Already Exists' })).toBeVisible()
  await expect(page.getByLabel('One-time administrator setup key')).toHaveCount(0)
  await page.getByRole('link', { name: 'Go to Admin Login' }).click()
  const other = await browser.newContext()
  const firstTab = await page.context().newPage()
  try {
    const second = await other.newPage()
    await second.goto('/login?portal=admin')
    async function signIn(target) {
      await target.getByLabel('Email address').fill(email)
      await target.getByLabel('Password', { exact: true }).fill(password)
      await target.getByRole('button', { name: 'Secure Admin Login' }).click()
    }
    await signIn(page)
    await expect(page).toHaveURL(/\/workspace\/admin$/)
    await firstTab.goto('/workspace/admin')
    await expect(firstTab.getByRole('heading', { name: 'Administrator workspace' })).toBeVisible()

    await signIn(second)
    await expect(second.getByRole('alert')).toHaveText('An administrator session is already active. Please sign out from the existing session before logging in again.')
    expect((await other.cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')).toBe(false)
    await expect(page.getByRole('heading', { name: 'Administrator workspace' })).toBeVisible()
    await page.getByRole('button', { name: 'Logout' }).click()
    await expect(page).toHaveURL(/\/login$/)
    await expect(firstTab).toHaveURL(/\/login$/)

    await signIn(second)
    await expect(second).toHaveURL(/\/workspace\/admin$/)
    await second.getByRole('button', { name: 'Logout' }).click()
    await expect(second).toHaveURL(/\/login$/)
  } finally {
    await firstTab.close()
    await other.close()
  }
})
