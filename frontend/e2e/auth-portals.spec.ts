import { expect, test } from '@playwright/test'

test('preserves landing entry points and supports keyboard portal selection', async ({ page }) => {
  await page.goto('/')
  const access = page.getByRole('region', { name: 'Reporting access' })
  await access.getByRole('link', { name: 'Login', exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)
  await expect(page.getByRole('heading', { name: 'User Portal' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Secure Sign In' })).toBeVisible()

  const user = page.getByRole('radio', { name: 'User', exact: true })
  const investigator = page.getByRole('radio', { name: 'Investigator', exact: true })
  const admin = page.getByRole('radio', { name: 'Admin', exact: true })
  await expect(user).toBeChecked()
  await user.press('ArrowRight')
  await expect(investigator).toBeFocused()
  await expect(investigator).toBeChecked()
  await expect(page.getByRole('heading', { name: 'Investigator Portal' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Secure Investigator Login' })).toBeVisible()
  await investigator.press('ArrowRight')
  await expect(admin).toBeFocused()
  await expect(admin).toBeChecked()
  await expect(page.getByRole('heading', { name: 'Administrator Portal' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Secure Admin Login' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Register', exact: true })).toHaveCount(0)

  await page.goto('/')
  await access.getByRole('link', { name: 'Register', exact: true }).click()
  await expect(page).toHaveURL(/\/register$/)
  await expect(user).toBeChecked()
  await expect(page.getByRole('textbox', { name: 'Full name' })).toBeVisible()
  for (const [role, link, notice] of [
    ['Investigator', 'Go to Investigator Login', 'Investigator accounts are created or authorized by the system administrator.'],
    ['Admin', 'Go to Admin Login', 'This system supports only one central administrator. Administrator registration is closed.'],
  ]) {
    await page.getByText(role, { exact: true }).click()
    await expect(page.getByText(notice, { exact: true })).toBeVisible()
    await expect(page.getByRole('textbox', { name: 'Email address' })).toHaveCount(0)
    await expect(page.getByRole('button', { name: 'Create account' })).toHaveCount(0)
    await page.getByRole('link', { name: link }).click()
    await expect(page).toHaveURL(new RegExp(`/login\\?portal=${role.toLowerCase()}$`))
    await expect(page.getByRole('radio', { name: role, exact: true })).toBeChecked()
    await page.goBack()
    await expect(page).toHaveURL(/\/register\?portal=/)
  }
})

test('all portal views fit both themes at mobile, tablet and desktop widths', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  for (const route of ['/login', '/register']) {
    await page.goto(route)
    for (const theme of ['light', 'dark']) {
      if (await page.locator('html').getAttribute('data-theme') !== theme) {
        await page.getByRole('button', { name: `Switch to ${theme} mode` }).click()
      }
      await expect(page.locator('html')).toHaveAttribute('data-theme', theme)
      for (const role of ['User', 'Investigator', 'Admin']) {
        await page.getByText(role, { exact: true }).click()
        await expect(page.getByRole('radio', { name: role, exact: true })).toBeChecked()
        for (const width of [320, 390, 768, 1440]) {
          await page.setViewportSize({ width, height: 900 })
          expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
        }
      }
    }
  }
})
