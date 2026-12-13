import { Buffer } from 'node:buffer'
import { randomUUID } from 'node:crypto'
import { readFile } from 'node:fs/promises'
import { setTimeout as delay } from 'node:timers/promises'
import process from 'node:process'
import { expect, test } from '@playwright/test'

test.skip(process.env.CHFS_AUTH_E2E !== '1', 'Run against a verified disposable backend database.')

function roleAccount(role) {
  return {
    email: process.env[`CHFS_E2E_${role}_EMAIL`],
    password: process.env[`CHFS_E2E_${role}_PASSWORD`],
  }
}

async function waitToRetry(response) {
  const seconds = Number(response.headers()['retry-after'])
  expect(seconds).toBeGreaterThan(0)
  expect(seconds).toBeLessThanOrEqual(60)
  await delay(seconds * 1000 + 250)
}

async function bearer(request, account) {
  const signIn = () => request.post('/api/v1/auth/login', {
    form: { username: account.email, password: account.password },
  })
  let response = await signIn()
  if (response.status() === 429) {
    await waitToRetry(response)
    response = await signIn()
  }
  expect(response.status()).toBe(200)
  const tokens = await response.json()
  return { headers: { Authorization: `Bearer ${tokens.access_token}` }, refreshToken: tokens.refresh_token }
}

test('investigates assigned cases and preserves evidence authorization and custody', async ({ page, browser, request }) => {
  test.setTimeout(150000)
  const admin = roleAccount('ADMIN')
  const investigator = roleAccount('INVESTIGATOR')
  test.skip(!admin.email || !admin.password || !investigator.email || !investigator.password, 'Synthetic role accounts are required.')
  const label = `Synthetic investigation ${randomUUID().slice(0, 8)}`
  const complainant = { email: `case-${randomUUID()}@example.org`, password: `Synthetic-${randomUUID()}` }
  const { headers: adminHeaders, refreshToken: adminRefresh } = await bearer(request, admin)
  let assignedTo
  const limit = 200
  for (let offset = 0; !assignedTo; offset += limit) {
    const response = await request.get(`/api/v1/users?limit=${limit}&offset=${offset}`, { headers: adminHeaders })
    expect(response.status()).toBe(200)
    const users = await response.json()
    assignedTo = users.find(user => user.email === investigator.email)
    if (users.length < limit) break
  }
  expect(Boolean(assignedTo)).toBe(true)
  const created = await request.post('/api/v1/users', {
    headers: adminHeaders,
    data: { ...complainant, full_name: 'Synthetic Incident Reporter', role: 'complainant' },
  })
  expect(created.status()).toBe(201)
  const owner = await created.json()
  const { headers: complainantHeaders } = await bearer(request, complainant)

  async function makeCase(title, assigned = true) {
    const response = await request.post('/api/v1/cases', {
      headers: complainantHeaders,
      data: { title, description: 'Synthetic complaint for the investigator workspace test.' },
    })
    expect(response.status()).toBe(201)
    const record = await response.json()
    if (assigned) {
      const assignment = await request.post(`/api/v1/cases/${record.id}/assignments`, {
        headers: adminHeaders, data: { investigator_id: assignedTo.id },
      })
      expect(assignment.status()).toBe(201)
    }
    return record
  }

  const target = await makeCase(`${label} primary`)
  for (let index = 1; index <= 10; index++) await makeCase(`${label} supporting ${index}`)
  const excluded = await makeCase(`${label} private`, false)
  const content = Buffer.from('Harmless synthetic investigator test attachment.\n')
  async function seedEvidence(record) {
    const upload = await request.post(`/api/v1/cases/${record.id}/evidence`, {
      headers: complainantHeaders,
      multipart: { source_platform: 'other', file: { name: 'synthetic-original.txt', mimeType: 'text/plain', buffer: content } },
    })
    expect(upload.status()).toBe(201)
    return upload.json()
  }
  await seedEvidence(target)
  const deniedFile = await seedEvidence(excluded)
  expect((await request.post('/api/v1/auth/logout', { data: { refresh_token: adminRefresh } })).status()).toBe(200)

  const browserErrors = []
  page.on('pageerror', error => browserErrors.push(error.name))
  page.on('console', message => {
    if (message.type() === 'error' && !/status of (401|404|409|429)/.test(message.text())) browserErrors.push(message.text())
  })
  await page.goto('/login')
  await page.getByText('Investigator', { exact: true }).click()
  await page.getByRole('textbox', { name: 'Email address' }).fill(investigator.email)
  await page.getByLabel('Password', { exact: true }).fill(investigator.password)
  async function signIn() {
    const login = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login'))
    await page.getByRole('button', { name: 'Secure Investigator Login' }).click()
    return login
  }
  let login = await signIn()
  if (login.status() === 429) {
    await expect(page.getByRole('alert')).toHaveText('Too many attempts. Wait before trying again.')
    await waitToRetry(login)
    login = await signIn()
  }
  expect(login.status()).toBe(200)
  const { access_token: accessToken } = await login.json()
  const investigatorHeaders = { Authorization: `Bearer ${accessToken}` }
  await expect(page.getByRole('heading', { name: 'Investigator workspace' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Evidence in recent cases' })).toBeVisible()
  await page.getByRole('link', { name: 'Open assigned cases' }).click()
  await page.getByRole('searchbox', { name: 'Search cases' }).fill(label)
  await expect(page.getByText('1–10 of 11')).toBeVisible()
  await expect(page.getByText(excluded.title)).toHaveCount(0)
  await page.getByLabel('Status', { exact: true }).selectOption('resolved')
  await expect(page.getByText('No matching cases')).toBeVisible()
  await page.getByLabel('Status', { exact: true }).selectOption('under_investigation')
  await page.getByLabel('Priority', { exact: true }).selectOption('medium')
  await page.getByLabel('Sort by').selectOption('oldest')
  await expect(page.getByRole('link', { name: target.title })).toBeVisible()
  await page.getByRole('button', { name: 'Next' }).click()
  await expect(page.getByText('11–11 of 11')).toBeVisible()
  await page.getByRole('button', { name: 'Previous' }).press('Enter')
  await page.getByRole('link', { name: target.title }).press('Enter')

  await expect(page.getByRole('heading', { name: target.title })).toBeVisible()
  const complaintDetails = page.getByRole('region', { name: 'Complaint details' })
  await expect(complaintDetails.getByText(owner.id, { exact: true })).toBeVisible()
  await expect(page.getByRole('main').getByText(complainant.email, { exact: true })).toHaveCount(0)
  await expect(page.getByText('Investigator assigned', { exact: true })).toBeVisible()
  await page.getByLabel('Investigation status').selectOption('closed')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByRole('checkbox', { name: /Confirm case closure/ })).toBeFocused()
  await page.getByLabel('Investigation status').selectOption('resolved')
  await page.getByLabel('Case priority').selectOption('high')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText('Investigation updated.', { exact: true })).toBeVisible()
  await expect(page.getByLabel('Investigation status')).toHaveValue('resolved')
  const edited = await request.get(`/api/v1/cases/${target.id}`, { headers: investigatorHeaders })
  expect((await edited.json())).toMatchObject({ status: 'resolved', priority: 'high' })

  const file = page.locator('.evidence-item').filter({ hasText: 'synthetic-original.txt' })
  await file.getByText('Evidence metadata', { exact: true }).press('Enter')
  await expect(file.getByText('Recorded SHA-256')).toBeVisible()
  await file.getByRole('button', { name: 'Verify integrity' }).click()
  await expect(file.getByText('Integrity verified. The hashes match.')).toBeVisible()
  const pending = page.waitForEvent('download')
  await file.getByRole('button', { name: 'Download original' }).click()
  const download = await pending
  expect(download.suggestedFilename()).toBe('synthetic-original.txt')
  expect((await readFile(await download.path())).equals(content)).toBe(true)
  await file.getByRole('button', { name: 'View custody history' }).click()
  const custody = file.getByRole('list')
  await expect(custody.getByText('downloaded', { exact: true })).toBeVisible()
  await expect(custody.getByText('verified', { exact: true })).toBeVisible()

  await page.getByLabel('Source platform').selectOption('other')
  await page.getByLabel('Evidence file').setInputFiles({ name: 'invalid.exe', mimeType: 'application/octet-stream', buffer: content })
  await page.getByRole('button', { name: 'Upload evidence' }).click()
  await expect(page.getByText('Choose a supported screenshot, email, chat export, or PDF.')).toBeVisible()
  await expect(page.getByLabel('Evidence file')).toBeFocused()
  await page.getByLabel('Evidence file').setInputFiles({ name: 'duplicate.txt', mimeType: 'text/plain', buffer: content })
  await page.getByRole('button', { name: 'Upload evidence' }).click()
  await expect(page.getByText('The submission conflicts with the current case or an existing file.')).toBeVisible()
  await page.getByLabel('Evidence file').setInputFiles({
    name: 'investigation-note.txt', mimeType: 'text/plain', buffer: Buffer.from('Harmless synthetic supplemental evidence.'),
  })
  await page.getByLabel('Sender identifier (optional)').fill('synthetic-sender')
  await page.getByLabel('Original timestamp (optional)').fill('2026-01-16T10:30')
  await page.getByLabel('Evidence description (optional)').fill('Synthetic supplemental file')
  await page.getByRole('button', { name: 'Upload evidence' }).click()
  await expect(page.getByText('Evidence uploaded successfully.')).toBeVisible()
  const added = page.locator('.evidence-item').filter({ hasText: 'investigation-note.txt' })
  await added.getByText('Evidence metadata', { exact: true }).click()
  await expect(added.getByText('synthetic-sender', { exact: true })).toBeVisible()

  for (const mode of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== mode) {
      await page.getByRole('button', { name: new RegExp(`Switch to ${mode} mode`, 'i') }).click()
    }
    for (const width of [320, 768, 1440]) {
      await page.setViewportSize({ width, height: 900 })
      expect(await page.evaluate(() => globalThis.document.documentElement.scrollWidth > globalThis.innerWidth)).toBe(false)
    }
  }

  for (const endpoint of [
    `/cases/${excluded.id}`, `/cases/${excluded.id}/timeline`, `/cases/${excluded.id}/evidence`,
    `/evidence/${deniedFile.id}`, `/evidence/${deniedFile.id}/custody`, `/evidence/${deniedFile.id}/download`,
  ]) {
    const response = await request.get(`/api/v1${endpoint}`, { headers: investigatorHeaders })
    expect(response.status()).toBe(404)
  }
  const deniedVerify = await request.post(`/api/v1/evidence/${deniedFile.id}/verify`, { headers: investigatorHeaders })
  expect(deniedVerify.status()).toBe(404)
  await page.goto(`/workspace/investigator/cases/${excluded.id}`)
  await expect(page.getByRole('alert')).toContainText('Case unavailable')
  await expect(page.getByRole('button', { name: 'Verify integrity' })).toHaveCount(0)
  await page.goto('/workspace/complainant')
  await expect(page.getByRole('heading', { name: 'Access denied' })).toBeVisible()
  const outsider = await browser.newPage()
  await outsider.goto('/workspace/investigator')
  await expect(outsider).toHaveURL(/\/login$/)
  await outsider.close()
  const deniedCaseUpdate = await request.patch(`/api/v1/cases/${target.id}`, {
    headers: complainantHeaders, data: { priority: 'critical' },
  })
  expect(deniedCaseUpdate.status()).toBe(403)
  await page.getByRole('link', { name: 'Open your workspace' }).click()
  await page.getByRole('button', { name: 'Logout' }).click()
  await expect(page).toHaveURL(/\/login$/)
  const revoked = await request.get(`/api/v1/cases/${target.id}`, { headers: investigatorHeaders })
  expect(revoked.status()).toBe(401)
  expect(browserErrors).toEqual([])
})
