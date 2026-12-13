import process from 'node:process'
import { expect, test } from '@playwright/test'

test('protects document referrers and enforces the built script policy', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content', 'no-referrer')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()

  if (process.env.CHFS_EXPECT_BUILT_CSP !== '1') return
  const policy = page.locator('meta[http-equiv="Content-Security-Policy"]')
  await expect(policy).toHaveAttribute('content', /script-src 'self'/)
  await expect(policy).toHaveAttribute('content', /object-src 'none'/)
  const violations = await page.evaluate(() => {
    const document = globalThis.document
    const record = new Promise(resolve => {
      document.addEventListener('securitypolicyviolation', event => resolve(event.effectiveDirective), { once: true })
    })
    const script = document.createElement('script')
    script.textContent = 'globalThis.chfsSecurityProbe = true'
    document.head.append(script)
    script.remove()
    return record
  })
  expect(violations).toBe('script-src-elem')
  expect(await page.evaluate(() => globalThis.chfsSecurityProbe)).toBeUndefined()
})
