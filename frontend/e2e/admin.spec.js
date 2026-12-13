import { Buffer } from 'node:buffer'
import { randomUUID } from 'node:crypto'
import process from 'node:process'
import { expect, test } from '@playwright/test'

test.skip(process.env.CHFS_AUTH_E2E !== '1', 'Run against a verified disposable backend database.')

test('manages accounts, cases, investigator assignments, evidence and audit events with an admin session', async ({ page, request, browser }) => {
  test.setTimeout(150_000)
  const email = process.env.CHFS_E2E_ADMIN_EMAIL
  const password = process.env.CHFS_E2E_ADMIN_PASSWORD
  test.skip(!email || !password, 'Synthetic administrator credentials are required.')
  const tag = randomUUID().slice(0, 8)
  const fixturePassword = `Synthetic9-${randomUUID()}`
  const errors = []
  page.on('pageerror', error => errors.push(error.name))
  page.on('console', message => {
    if (message.type() === 'error' && !/status of (400|401|403|404|409)/.test(message.text())) errors.push(message.text())
  })
  await page.goto('/login')
  await page.getByText('Admin', { exact: true }).click()
  const portal = page.getByRole('region', { name: 'Administrator Portal', exact: true })
  const loginButton = portal.getByRole('button', { name: 'Secure Admin Login' })
  await expect(loginButton).toBeVisible()
  await expect(loginButton).toBeEnabled()
  await portal.getByRole('textbox', { name: 'Email address' }).fill(email)
  await portal.getByLabel('Password', { exact: true }).fill(password)
  const pendingLogin = page.waitForResponse(response => response.url().endsWith('/api/v1/auth/login') && response.ok())
  await loginButton.click()
  const headers = { Authorization: `Bearer ${(await (await pendingLogin).json()).access_token}` }
  await expect(page.getByRole('heading', { name: 'Administrator workspace' })).toBeVisible()
  const assertStatus = async (pending, status) => {
    const response = await pending
    expect(response.status()).toBe(status)
    return response
  }
  const myAccount = await (await assertStatus(request.get('/api/v1/users/me', { headers }), 200)).json()
  const targetEmail = `admin-case-${tag}@example.org`
  const owner = await (await assertStatus(request.post('/api/v1/users', {
    headers, data: { full_name: `Synthetic ${tag} Owner`, email: targetEmail, password: fixturePassword, role: 'complainant' },
  }), 201)).json()
  const first = await (await assertStatus(request.post('/api/v1/users', {
    headers, data: { full_name: `Synthetic ${tag} Primary investigator`, email: `first-${tag}@example.org`, password: fixturePassword, role: 'investigator' },
  }), 201)).json()
  const inactive = await (await assertStatus(request.post('/api/v1/users', {
    headers, data: { full_name: `Synthetic ${tag} Inactive investigator`, email: `inactive-${tag}@example.org`, password: fixturePassword, role: 'investigator' },
  }), 201)).json()
  await assertStatus(request.patch(`/api/v1/admin/users/${inactive.id}`, { headers, data: { is_active: false } }), 200)
  for (let index = 0; index < 8; index++) {
    await assertStatus(request.post('/api/v1/users', {
      headers, data: { full_name: `Synthetic ${tag} Account ${index}`, email: `user-${tag}-${index}@example.org`,
        password: fixturePassword, role: 'complainant' },
    }), 201)
  }
  const name = `Synthetic ${tag} Complaint`
  const record = await (await assertStatus(request.post('/api/v1/cases', {
    headers, data: { title: name, description: 'Synthetic complaint for the administrator workspace test.', complainant_id: owner.id },
  }), 201)).json()
  await assertStatus(request.post(`/api/v1/cases/${record.id}/evidence`, {
    headers, multipart: { source_platform: 'other', file: {
      name: 'admin-synthetic-evidence.txt', mimeType: 'text/plain', buffer: Buffer.from('Harmless synthetic evidence for the admin test.'),
    } },
  }), 201)
  const stats = await (await assertStatus(request.get('/api/v1/admin/stats', { headers }), 200)).json()
  await page.reload()
  await expect(page.locator('.case-stat').filter({ hasText: 'Registered users' }).locator('strong'))
    .toHaveText(String(stats.users_active + stats.users_inactive))
  await expect(page.locator('.case-stat').filter({ hasText: 'Evidence files' }).locator('strong')).toHaveText(String(stats.evidence_total))
  await expect(page.getByRole('heading', { name: 'Cases by priority' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Case assignment coverage' })).toBeVisible()
  await page.getByRole('button', { name: 'Show assignment coverage' }).click()
  await expect(page.locator('#assignment-coverage').getByText('Unassigned', { exact: true })).toBeVisible()

  await page.getByRole('link', { name: 'Manage users' }).click()
  const search = page.getByRole('searchbox', { name: 'Search accounts' })
  await search.fill(tag)
  await expect(page.getByText('1–10 of 11')).toBeVisible()
  await page.getByRole('button', { name: 'Next' }).press('Enter')
  await expect(page.getByText('11–11 of 11')).toBeVisible()
  await page.getByLabel('Sort accounts').selectOption('name')
  await page.getByLabel('Role', { exact: true }).selectOption('investigator')
  await page.getByLabel('Account status', { exact: true }).selectOption('inactive')
  await expect(page.getByRole('link', { name: inactive.full_name })).toBeVisible()
  await expect(page.getByRole('link', { name: first.full_name })).toHaveCount(0)

  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Investigators' }).click()
  await page.getByRole('button', { name: 'Create investigator' }).press('Enter')
  const create = page.getByRole('dialog', { name: 'Create investigator' })
  const replacementName = `Synthetic ${tag} Replacement`
  await create.getByLabel('Full name').fill(replacementName)
  await create.getByLabel('Email address').fill(`replace-${tag}@example.org`)
  await create.getByLabel('Initial password').fill('short')
  await create.getByRole('button', { name: 'Confirm account creation' }).click()
  await expect(create.getByRole('alert')).toContainText('Use 8 or more characters')
  await expect(create.getByLabel('Initial password')).toBeFocused()
  await create.getByLabel('Initial password').fill(fixturePassword)
  let createRequests = 0
  page.on('request', outgoing => {
    if (outgoing.method() === 'POST' && outgoing.url().endsWith('/api/v1/users')) createRequests++
  })
  await create.getByRole('button', { name: 'Confirm account creation' }).click({ clickCount: 2 })
  await expect(page.getByText('Account created.', { exact: true })).toBeVisible()
  expect(createRequests).toBe(1)
  await page.getByRole('searchbox', { name: 'Search accounts' }).fill(replacementName)
  await page.getByRole('link', { name: replacementName }).click()
  await expect(page.getByRole('heading', { name: 'Assigned investigations' })).toBeVisible()
  const replacementId = (await (await request.get('/api/v1/users?limit=200', { headers })).json()).find(user => user.full_name === replacementName).id

  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Cases', exact: true }).click()
  await expect(page.getByRole('main')).toBeFocused()
  await page.getByRole('searchbox', { name: 'Search cases' }).fill(tag)
  await page.getByLabel('Status', { exact: true }).selectOption('submitted')
  await page.getByLabel('Sort cases').selectOption('title')
  const caseRow = page.getByRole('row').filter({ hasText: name })
  await expect(caseRow.getByText('Unassigned', { exact: true })).toBeVisible()
  await page.setViewportSize({ width: 320, height: 900 })
  const scrollingTable = page.getByRole('region', { name: 'Cases and assignments' })
  await expect(scrollingTable).toHaveAttribute('tabindex', '0')
  await expect(scrollingTable).toHaveAccessibleDescription('Scroll horizontally to see more columns.')
  await expect(scrollingTable.getByRole('columnheader', { name: 'Priority' })).toHaveCSS('white-space', 'nowrap')
  await scrollingTable.press('ArrowRight')
  await expect.poll(() => scrollingTable.evaluate(element => element.scrollLeft)).toBeGreaterThan(0)
  await page.setViewportSize({ width: 1440, height: 900 })
  await expect(scrollingTable).toHaveAttribute('tabindex', '-1')
  await caseRow.getByRole('link', { name }).click()
  await page.getByRole('button', { name: 'Assign investigator', exact: true }).click()
  const assign = page.getByRole('dialog', { name: 'Assign investigator' })
  await expect(assign.getByRole('option').filter({ hasText: inactive.full_name })).toHaveCount(0)
  await assign.getByLabel('Eligible investigator').selectOption(first.id)
  await assign.getByRole('button', { name: 'Cancel' }).click()
  await expect(page.getByText('This case is unassigned.')).toBeVisible()
  await page.getByRole('button', { name: 'Assign investigator', exact: true }).click()
  await assign.getByLabel('Eligible investigator').selectOption(first.id)
  await assertStatus(request.patch(`/api/v1/admin/users/${first.id}`, { headers, data: { is_active: false } }), 200)
  await assign.getByRole('button', { name: 'Confirm assign investigator' }).click()
  await expect(page.getByRole('alert')).toContainText('The selected account is no longer eligible.')
  await assertStatus(request.patch(`/api/v1/admin/users/${first.id}`, { headers, data: { is_active: true } }), 200)
  await page.reload()
  await page.getByRole('button', { name: 'Assign investigator', exact: true }).click()
  await assign.getByLabel('Eligible investigator').selectOption(first.id)
  await assign.getByRole('button', { name: 'Confirm assign investigator' }).click()
  const assignmentTable = page.getByRole('table', { name: 'Current and previous assignments' })
  const primary = assignmentTable.getByRole('row').filter({ hasText: first.full_name })
  await expect(primary.getByText('Active', { exact: true })).toBeVisible()
  await primary.getByRole('button', { name: 'Reassign' }).click()
  const replace = page.getByRole('dialog', { name: 'Reassign' })
  await replace.getByLabel('Eligible investigator').selectOption(replacementId)
  await replace.getByRole('button', { name: 'Confirm reassign' }).click()
  await expect(primary.getByText('Removed', { exact: true })).toBeVisible()
  const replacement = assignmentTable.getByRole('row').filter({ hasText: replacementName })
  await expect(replacement.getByText('Active', { exact: true })).toBeVisible()
  await replacement.getByRole('link', { name: replacementName }).click()
  await page.getByRole('button', { name: 'Show workload' }).click()
  await expect(page.getByRole('link', { name, exact: true })).toBeVisible()
  await page.getByRole('link', { name, exact: true }).click()

  await page.getByRole('button', { name: 'Update case' }).click()
  const update = page.getByRole('dialog', { name: 'Update case' })
  await update.getByLabel('Case status').selectOption('closed')
  await update.getByLabel('Case priority').selectOption('critical')
  await update.getByRole('button', { name: 'Confirm case update' }).click()
  await expect(page.getByText('Closed cases cannot receive new assignments.')).toBeVisible()
  await replacement.getByRole('button', { name: 'Remove assignment' }).click()
  await page.getByRole('dialog', { name: 'Remove assignment' }).getByRole('button', { name: 'Confirm remove assignment' }).click()
  await expect(replacement.getByText('Removed', { exact: true })).toBeVisible()
  const evidence = page.locator('.evidence-item').filter({ hasText: 'admin-synthetic-evidence.txt' })
  await evidence.getByText('Evidence metadata', { exact: true }).click()
  await expect(evidence.getByText('Recorded SHA-256')).toBeVisible()
  await evidence.getByRole('button', { name: 'Verify integrity' }).click()
  await expect(evidence.getByText('Integrity verified. The hashes match.')).toBeVisible()
  const download = page.waitForEvent('download')
  await evidence.getByRole('button', { name: 'Download original' }).click()
  expect((await download).suggestedFilename()).toBe('admin-synthetic-evidence.txt')
  await evidence.getByRole('button', { name: 'View custody history' }).click()
  await expect(evidence.getByRole('list').getByText('verified', { exact: true })).toBeVisible()

  await page.getByRole('navigation', { name: 'Workspace navigation' }).getByRole('link', { name: 'Audit logs' }).click()
  await page.getByLabel('Actor ID').fill('bad-id')
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.getByRole('alert')).toContainText('Enter a valid actor account ID.')
  await page.getByLabel('Actor ID').fill(myAccount.id)
  await page.getByLabel('Action', { exact: true }).fill('case.update')
  await page.getByLabel('Resource ID').fill(record.id)
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.getByRole('table', { name: 'Audit events' }).getByText('case.update', { exact: true })).toBeVisible()
  await expect(page.getByText('1–1 of 1')).toBeVisible()
  await page.getByRole('button', { name: 'Clear filters' }).click()
  await page.getByRole('navigation', { name: 'Audit pagination' }).getByRole('button', { name: 'Next' }).click()
  await expect(page.getByText(/11–20 of/)).toBeVisible()

  await page.goto(`/workspace/admin/users/${replacementId}`)
  await page.getByRole('button', { name: 'Manage account access' }).click()
  const account = page.getByRole('dialog', { name: 'Manage account access' })
  await account.getByLabel('Account role').selectOption('complainant')
  await account.getByLabel('Account status').selectOption('inactive')
  await account.getByRole('button', { name: 'Confirm access changes' }).click()
  await expect(page.getByText('Account access updated.')).toBeVisible()
  await expect(page.getByText('Complainant account')).toBeVisible()
  await expect(page.getByText('Inactive', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Manage account access' }).click()
  await account.getByLabel('Account status').selectOption('active')
  await account.getByRole('button', { name: 'Confirm access changes' }).click()
  await expect(page.getByText('Active', { exact: true })).toBeVisible()

  await page.goto(`/workspace/admin/users/${myAccount.id}`)
  await expect(page.getByText('Use the profile screen to review your own account.')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Manage account access' })).toHaveCount(0)
  await assertStatus(request.patch(`/api/v1/admin/users/${myAccount.id}`, { headers, data: { role: 'complainant' } }), 400)
  const ownerLogin = await (await assertStatus(request.post('/api/v1/auth/login', {
    form: { username: targetEmail, password: fixturePassword },
  }), 200)).json()
  const ownerHeaders = { Authorization: `Bearer ${ownerLogin.access_token}` }
  await assertStatus(request.get('/api/v1/admin/stats', { headers: ownerHeaders }), 403)
  await assertStatus(request.get('/api/v1/users', { headers: ownerHeaders }), 403)
  await assertStatus(request.patch(`/api/v1/admin/users/${owner.id}`, { headers: ownerHeaders, data: { role: 'admin' } }), 403)
  await assertStatus(request.post(`/api/v1/cases/${record.id}/assignments`, {
    headers: ownerHeaders, data: { investigator_id: first.id },
  }), 403)
  const outsider = await browser.newPage()
  await outsider.goto('/workspace/admin/audit')
  await expect(outsider).toHaveURL(/\/login$/)
  await outsider.close()
  await page.goto('/workspace/admin')
  await expect(page.getByRole('heading', { name: 'Administrator workspace' })).toBeVisible()
  for (const theme of ['light', 'dark']) {
    if (await page.locator('html').getAttribute('data-theme') !== theme) {
      await page.getByRole('button', { name: new RegExp(`Switch to ${theme} mode`, 'i') }).click()
    }
    for (const width of [320, 375, 390, 768, 1024, 1280, 1440, 1920]) {
      await page.setViewportSize({ width, height: 900 })
      await expect.poll(async () => page.evaluate(() => globalThis.document.documentElement.scrollWidth),
        { message: `Admin overview fits at ${width}px in ${theme} mode` }).toBe(width)
    }
  }
  await page.getByRole('button', { name: 'Logout' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await assertStatus(request.get('/api/v1/admin/stats', { headers }), 401)
  expect(errors).toEqual([])
})
