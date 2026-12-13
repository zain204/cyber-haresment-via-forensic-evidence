import { Buffer } from 'node:buffer'
import { createHash, randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import process from 'node:process'
import { expect, test } from '@playwright/test'

test.skip(process.env.CHFS_AUTH_E2E !== '1', 'Run against a verified disposable backend database.')

test.afterEach(async ({ page, context }) => {
  if (!(await context.cookies()).some(cookie => cookie.name === '__Host-chfs-refresh')) return
  const status = await page.evaluate(async () => (await globalThis.fetch('/api/v1/auth/logout', {
    method: 'POST', headers: { 'X-CHFS-Session': 'browser' }, credentials: 'same-origin',
  })).status)
  expect(status).toBe(200)
})

async function loginWithRetry(signIn) {
  let response = await signIn()
  if (response.status() === 429) {
    const seconds = Number(response.headers()['retry-after'])
    expect(seconds).toBeGreaterThan(0)
    expect(seconds).toBeLessThanOrEqual(60)
    await delay(seconds * 1000 + 250)
    response = await signIn()
  }
  expect(response.status()).toBe(200)
  return response.json()
}

test('inspects evidence, records custody, handles unavailable AI and verifies the generated PDF', async ({ page, context, request }) => {
  test.setTimeout(200_000)
  const email = process.env.CHFS_E2E_ADMIN_EMAIL
  const password = process.env.CHFS_E2E_ADMIN_PASSWORD
  test.skip(!email || !password, 'Synthetic administrator credentials required.')
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  const errors = []
  page.on('pageerror', error => errors.push(error.name))
  page.on('console', message => {
    if (message.type() === 'error' && !/status of (401|403|404|429|503)/.test(message.text())) errors.push(message.text())
  })
  await page.goto('/login')
  await page.getByText('Admin', { exact: true }).click()
  const portal = page.getByRole('region', { name: 'Administrator Portal', exact: true })
  const loginButton = portal.getByRole('button', { name: 'Secure Admin Login' })
  await expect(loginButton).toBeVisible()
  await expect(loginButton).toBeEnabled()
  await portal.getByRole('textbox', { name: 'Email address' }).fill(email)
  await portal.getByLabel('Password', { exact: true }).fill(password)
  const session = await loginWithRetry(async () => {
    const response = page.waitForResponse(item => item.url().endsWith('/api/v1/auth/login') && item.request().method() === 'POST')
    await loginButton.click()
    return response
  })
  const headers = { Authorization: `Bearer ${session.access_token}` }
  const tokenLogin = async (username, password) => {
    const tokens = await loginWithRetry(() => request.post('/api/v1/auth/login', { form: { username, password } }))
    return { Authorization: `Bearer ${tokens.access_token}` }
  }
  const tag = randomUUID().slice(0, 8)
  const owner = { full_name: 'Synthetic Forensic Reporter', email: `forensics-${tag}@example.org`, password: `Synthetic-${randomUUID()}`, role: 'complainant' }
  const userResponse = await request.post('/api/v1/users', { headers, data: owner })
  expect(userResponse.status()).toBe(201)
  const caseResponse = await request.post('/api/v1/cases', {
    headers, data: { title: `Synthetic forensic case ${tag}`, description: 'Harmless synthetic forensic sample for browser verification.',
      complainant_id: (await userResponse.json()).id },
  })
  expect(caseResponse.status()).toBe(201)
  const record = await caseResponse.json()
  const bytes = Buffer.from('12/01/2026, 10:16 pm - Synthetic Sender: Harmless forensic sample message.\n')
  const sha256 = createHash('sha256').update(bytes).digest('hex')
  const upload = await request.post(`/api/v1/cases/${record.id}/evidence`, {
    headers, multipart: { source_platform: 'whatsapp', file: { name: 'synthetic-chat.txt', mimeType: 'text/plain', buffer: bytes } },
  })
  expect(upload.status()).toBe(201)
  const stored = await upload.json()
  await page.goto(`/workspace/admin/cases/${record.id}`)
  const file = page.locator('.evidence-item').filter({ hasText: 'synthetic-chat.txt' })
  await file.getByText('Evidence metadata', { exact: true }).press('Enter')
  await expect(file.getByText(sha256, { exact: true })).toBeVisible()
  await file.getByRole('button', { name: 'Copy SHA-256' }).click()
  await expect(file.getByText('SHA-256 copied.')).toBeVisible()
  expect(await page.evaluate(() => globalThis.navigator.clipboard.readText())).toBe(sha256)
  await file.getByRole('button', { name: 'Verify integrity' }).click()
  await expect(file.getByText('Integrity verified. The hashes match.')).toBeVisible()
  await file.getByRole('button', { name: 'Check local ledger' }).click()
  await expect(file.getByText('File and local ledger checks passed')).toBeVisible()
  const original = page.waitForEvent('download')
  await file.getByRole('button', { name: 'Download original' }).click()
  expect((await readFile(await (await original).path())).equals(bytes)).toBe(true)
  await file.getByRole('button', { name: 'View custody history' }).click()
  const custody = file.getByRole('list', { name: 'Chronological custody history' })
  await expect(custody.getByText('downloaded', { exact: true })).toBeVisible()
  const timestamps = await custody.locator('time').evaluateAll(times => times.map(time => Date.parse(time.dateTime)))
  expect(timestamps).toEqual([...timestamps].sort((a, b) => a - b))

  await page.getByRole('searchbox', { name: 'Search evidence' }).fill('unmatched sample')
  await expect(page.getByText('No matching evidence')).toBeVisible()
  await page.getByRole('searchbox', { name: 'Search evidence' }).fill('synthetic-chat')
  await page.getByLabel('Evidence integrity').selectOption('verified')
  await expect(file).toBeVisible()
  await file.getByRole('button', { name: 'Analysis and review' }).click()
  const analysis = file.getByRole('region', { name: 'Forensic analysis' })
  await expect(analysis.getByRole('button', { name: 'Request analysis' })).toBeDisabled()
  await analysis.getByRole('button', { name: 'Parse evidence' }).click()
  await expect(analysis.getByText(/Parser recorded 1 message/)).toBeVisible()
  await analysis.getByRole('button', { name: 'Parsed text' }).click()
  await expect(analysis.getByText('Harmless forensic sample message.')).toBeVisible()
  await analysis.getByRole('button', { name: 'Request analysis' }).click()
  await expect(analysis.getByRole('alert')).toContainText('OCR or classification service unavailable.', { timeout: 20_000 })
  await expect(analysis.getByText('No stored analysis results.')).toBeVisible()
  await file.getByRole('button', { name: 'Analysis and review' }).click()

  await page.getByRole('button', { name: 'Investigation timeline' }).click()
  const timeline = page.getByRole('region', { name: 'Investigation timeline' })
  await expect(timeline.getByText(`Case ${record.case_number} created`, { exact: true })).toBeVisible()
  await timeline.getByLabel('Event type').selectOption('evidence_uploaded')
  await expect(timeline.getByText(`Evidence ${stored.evidence_number} uploaded`, { exact: true })).toBeVisible()
  await timeline.getByLabel('Include dated evidence messages').check()
  await expect(timeline.getByText('Evidence timestamp', { exact: true })).toBeVisible()
  await timeline.getByLabel('Timeline order').selectOption('asc')

  await page.getByRole('button', { name: 'Forensic reports' }).click()
  const reports = page.getByRole('region', { name: 'Case reports' })
  await expect(reports.locator('..')).toHaveCSS('animation-name', 'forensic-reveal')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(reports.locator('..')).toHaveCSS('animation-name', 'none')
  await reports.getByLabel('Report title (optional)').fill('abc')
  await reports.getByRole('button', { name: 'Generate forensic report' }).click()
  await expect(reports.getByRole('alert')).toContainText('Enter at least five characters')
  await reports.getByLabel('Report title (optional)').fill(`Synthetic forensic report ${tag}`)
  let reportRequests = 0
  page.on('request', outgoing => {
    if (outgoing.method() === 'POST' && outgoing.url().endsWith('/reports')) reportRequests++
  })
  await reports.getByRole('button', { name: 'Generate forensic report' }).click({ clickCount: 2 })
  await expect(reports.getByText('Forensic report generated.')).toBeVisible()
  expect(reportRequests).toBe(1)
  await reports.getByRole('button', { name: 'Verify report' }).click()
  await expect(reports.getByText('File and local ledger checks passed')).toBeVisible()
  const pdf = page.waitForEvent('download')
  await reports.getByRole('button', { name: 'Download report PDF' }).click()
  const download = await pdf
  const pdfBytes = await readFile(await download.path())
  expect(pdfBytes.subarray(0, 5).toString()).toBe('%PDF-')
  const report = (await (await request.get(`/api/v1/cases/${record.id}/reports`, { headers })).json())[0]
  expect(createHash('sha256').update(pdfBytes).digest('hex')).toBe(report.file_sha256)
  await expect(timeline.getByText(`Report ${report.report_number} generated`, { exact: true })).toBeVisible()
  const complainant = await tokenLogin(owner.email, owner.password)
  for (const path of [`/cases/${record.id}/timeline`, `/evidence/${stored.id}/analysis`, `/reports/${report.id}/download`]) {
    expect((await request.get(`/api/v1${path}`, { headers: complainant })).status()).toBe(403)
  }
  if (process.env.CHFS_E2E_INVESTIGATOR_EMAIL && process.env.CHFS_E2E_INVESTIGATOR_PASSWORD) {
    const investigator = await tokenLogin(process.env.CHFS_E2E_INVESTIGATOR_EMAIL, process.env.CHFS_E2E_INVESTIGATOR_PASSWORD)
    for (const path of [`/cases/${record.id}`, `/evidence/${stored.id}/analysis`, `/reports/${report.id}/verify`]) {
      expect((await request.get(`/api/v1${path}`, { headers: investigator })).status()).toBe(404)
    }
  }
  for (const theme of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== theme) {
      await page.getByRole('button', { name: new RegExp(`Switch to ${theme} mode`, 'i') }).click()
    }
    for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      await expect.poll(async () => page.evaluate(() => globalThis.document.documentElement.scrollWidth)).toBe(width)
    }
  }
  await page.getByRole('button', { name: 'Logout' }).click()
  await expect(page).toHaveURL(/\/login$/)
  expect(errors).toEqual([])
})
