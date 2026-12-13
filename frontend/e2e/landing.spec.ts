import { expect, test } from '@playwright/test'

test('offers keyboard access to the landing content and links to the account routes', async ({ page }) => {
  await page.goto('/')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByRole('main')).toBeFocused()

  for (const heading of [
    'About the system',
    'System features',
    'How the system works',
    'Digital evidence protection',
    'Privacy and confidentiality',
  ]) {
    await expect(page.getByRole('heading', { name: heading, level: 2 })).toBeVisible()
  }

  const access = page.getByRole('region', { name: 'Reporting access' })
  await expect(page.getByRole('link', { name: 'Report Cyber Harassment' })).toHaveAttribute('href', '/register')
  await expect(access.getByRole('link', { name: 'Login' })).toHaveAttribute('href', '/login')
  await expect(access.getByRole('link', { name: 'Register' })).toHaveAttribute('href', '/register')
  await expect(access.getByText('Create a complainant account or sign in to submit a complaint and track its status.')).toBeVisible()
})

test('desktop landing links reach every section and the footer returns to the top', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/')
  const nav = page.getByRole('navigation', { name: 'Main navigation' })
  for (const [label, fragment] of [
    ['About', 'about'], ['Features', 'features'], ['How it works', 'workflow'],
    ['Evidence', 'evidence-protection'], ['Privacy', 'privacy'],
  ]) {
    await nav.getByRole('link', { name: label, exact: true }).click()
    await expect(page).toHaveURL(new RegExp(`#${fragment}$`))
    await expect(page.locator(`#${fragment}`)).toBeVisible()
  }
  await page.getByRole('link', { name: 'Back to top' }).click()
  await expect(page).toHaveURL(/#top$/)
  await expect(page.getByRole('heading', { level: 1 })).toBeInViewport()
})

test('mobile navigation supports keyboard selection and moves to its section', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')

  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeHidden()
  const menu = page.getByRole('button', { name: 'Open navigation' })
  await menu.press('Enter')
  await expect(page.getByRole('menu')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(menu).toBeFocused()

  await menu.press('Enter')
  await page.getByRole('menuitem', { name: 'Privacy' }).press('Enter')
  await expect(page).toHaveURL(/#privacy$/)
  await expect(page.getByRole('menu')).toBeHidden()
  await expect(page.getByRole('heading', { name: 'Privacy and confidentiality' })).toBeInViewport()
})
