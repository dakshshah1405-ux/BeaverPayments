import { expect, test, type Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'

// The class report's screenshots by default; set SHOTS_DIR to keep them somewhere else.
const SHOTS = process.env.SHOTS_DIR ? path.resolve(process.env.SHOTS_DIR) : path.resolve(__dirname, '..', '..', 'report', 'screenshots')
fs.mkdirSync(SHOTS, { recursive: true })
const shot = (page: Page, name: string) => page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: false })

// 1x1 PNG used as a receipt photo when the AI is offline (values are typed in by hand)
const PNG = Buffer.from(
  '89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de0000000c4944415478' +
  '9c63f80f00000101000518d84e0000000049454e44ae426082', 'hex')

const go = (page: Page, name: string | RegExp) => page.locator('nav.side').getByRole('link', { name }).click()

async function login(page: Page, name: string) {
  await page.goto('/')
  await page.evaluate(() => localStorage.clear())
  await page.goto('/')
  await page.getByRole('button', { name: new RegExp(name) }).click()
  await expect(page.getByText(`Hi, ${name.split(' ')[0]}`)).toBeVisible()
}

// Tests run in file order on one worker against one seeded database (see playwright.config.ts).

test('login page and dashboard', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'BeaverPayments' })).toBeVisible()
  await shot(page, '01_login')
  await login(page, 'Daksh Shah')
  await expect(page.getByRole('heading', { name: /\d{4} budget$/ })).toBeVisible()
  await shot(page, '02_dashboard')
})

test('TS-01 create semester budget with Planner Agent draft', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Budget')
  await page.getByRole('button', { name: 'New budget' }).click()
  await page.getByRole('button', { name: 'Draft with Planner Agent' }).click()
  await expect(page.locator('.pill.agent').first()).toBeVisible({ timeout: 60_000 })
  const rows = page.locator('.card').filter({ hasText: 'New budget' }).locator('tbody tr')
  // edit one amount, reject one line
  await rows.nth(0).locator('input').nth(1).fill('1400')
  await rows.nth(4).getByRole('button', { name: 'Reject' }).click()
  await shot(page, '03_budget_planner_draft')
  // a negative amount blocks saving (sub-step 4)
  await rows.nth(1).locator('input').nth(1).fill('-50')
  await expect(page.getByRole('button', { name: 'Save budget' })).toBeDisabled()
  await rows.nth(1).locator('input').nth(1).fill('500')
  await page.getByRole('button', { name: 'Save budget' }).click()
  await expect(page.getByRole('heading', { name: 'Spring 2027' })).toBeVisible()
})

test('TS-02 validate funding request, flag with citation, fix and export', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Funding requests')
  await page.getByRole('link', { name: 'Garba Night' }).click()
  await page.getByRole('button', { name: 'Validate' }).click()
  const flag = page.locator('.flag').filter({ hasText: '§3.2.5' })
  await expect(flag).toBeVisible({ timeout: 60_000 })
  await expect(page.getByRole('button', { name: 'Export PDF packet' })).toBeDisabled()
  await shot(page, '04_request_flagged')
  // fix: lower the food cost to $950 and validate again
  await page.locator('tbody tr').first().locator('input').nth(2).fill('950')
  await page.getByRole('button', { name: 'Validate' }).click()
  // wait for the new check to finish (old flag gone, no "Not checked yet" while it runs, button enabled again)
  await expect(flag).toHaveCount(0, { timeout: 60_000 })
  await expect(page.getByText('Not checked yet')).toHaveCount(0, { timeout: 60_000 })
  await expect(page.getByRole('button', { name: 'Validate' })).toBeEnabled({ timeout: 60_000 })
  // The agent may also raise a question (for example whether 40 academic days remain when a break falls before
  // the event). UC-02: a person dismisses it with a reason, and the request becomes ready.
  const dismiss = page.getByRole('button', { name: 'Dismiss…' })
  while (await dismiss.count()) {
    await dismiss.first().click()
    await page.getByPlaceholder('Why is this OK? (required)').fill('Checked the academic calendar: more than 40 academic days remain.')
    await page.getByRole('button', { name: 'Dismiss flag' }).click()
    await expect(page.getByRole('button', { name: 'Dismiss flag' })).toHaveCount(0)
  }
  await expect(page.getByText('Ready to submit').first()).toBeVisible()
  await shot(page, '05_request_ready')
  // Export is enabled now. Fetch the packet through the API with the signed-in user's token:
  // headless Edge on Windows crashes after a real download, which would take the next test down with it.
  await expect(page.getByRole('button', { name: 'Export PDF packet' })).toBeEnabled()
  const token = await page.evaluate(() => localStorage.getItem('clubledger_token'))
  const id = page.url().split('/').pop()
  const res = await page.request.get(`/api/requests/${id}/export`, { headers: { Authorization: `Bearer ${token}` } })
  expect(res.status()).toBe(200)
  const pdf = await res.body()
  expect(pdf.subarray(0, 4).toString()).toBe('%PDF')
  fs.writeFileSync(path.join(SHOTS, 'garba_night_packet.pdf'), pdf)
})

async function newReimbursement(page: Page, event: string, total: string, store: string, what: string) {
  await go(page, 'Reimbursements')
  await page.getByRole('button', { name: 'New reimbursement' }).click()
  await page.locator('input[type=file]').setInputFiles({ name: 'receipt.png', mimeType: 'image/png', buffer: PNG })
  // wait for the Receipt Agent's answer (filled-in values, or a request to type them when the AI is offline)
  await expect(page.getByText(/Receipt Agent filled this in|Please type the store/)).toBeVisible({ timeout: 60_000 })
  await page.getByLabel('2. Which event was it for?').selectOption({ label: event })
  await page.getByLabel('Total paid ($)').fill(total)
  await page.getByLabel('Store').fill(store)
  await page.getByLabel('What was it for?').fill(what)
}

test('TS-03 submit reimbursement tagged with an event (over-budget flag)', async ({ page }) => {
  await login(page, 'Priya Patel')
  await newReimbursement(page, 'Cricket Tournament', '350', 'Dick\'s Sporting Goods', 'Bats and tape balls')
  await expect(page.getByText(/Cricket Tournament only has .* left/)).toBeVisible()   // $300 event budget
  await shot(page, '06_reimbursement_form')
  await page.getByRole('button', { name: 'Confirm and submit' }).click()
  await expect(page.getByText('Submitted. The treasurer has been notified.')).toBeVisible()
  await expect(page.getByText('over budget').first()).toBeVisible()
})

test('TS-05 step 1: handoff is blocked while reimbursements are pending', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Year-End Handoff')
  await page.getByRole('button', { name: 'Start Year-End Handoff' }).click()
  await expect(page.getByText('Resolve these open items before the handoff.')).toBeVisible()
  await expect(page.getByText(/Reimbursement #\d+ \(\$350\.00, Cricket Tournament\) is pending/)).toBeVisible()
  await shot(page, '11_handoff_blocked')
})

test('TS-04 approvals: treasurer, adviser sign-off, reject needs reason', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Approvals')
  await expect(page.getByText('Audit Agent').first()).toBeVisible()
  await shot(page, '07_approvals')
  const lights = page.locator('.card').filter({ hasText: '$42.99' })
  await lights.getByRole('button', { name: 'Approve' }).click()
  await expect(lights).toHaveCount(0)
  const dj = page.locator('.card').filter({ hasText: '$600.00' })
  await dj.getByRole('button', { name: 'Approve' }).click()
  await expect(dj.getByText('Waiting for adviser')).toBeVisible()
  const posters = page.locator('.card').filter({ hasText: '$350.00' })
  await posters.getByRole('button', { name: 'Reject…' }).click()
  await expect(posters.getByRole('button', { name: 'Reject', exact: true })).toBeDisabled()
  await posters.getByPlaceholder('Reason (required)').fill('Over the tournament budget; buy half now')
  await posters.getByRole('button', { name: 'Reject', exact: true }).click()
  await expect(posters).toHaveCount(0)

  await login(page, 'Dr. Anita Rao')
  await go(page, 'Approvals')
  await expect(page.locator('.card').filter({ hasText: '$600.00' })).toBeVisible()
  await shot(page, '08_adviser_signoff')
  await page.locator('.card').filter({ hasText: '$600.00' }).getByRole('button', { name: 'Approve' }).click()
  await expect(page.getByText('Nothing is waiting.')).toBeVisible()
})

test('SASA: reimbursement for an event, approved, paid from the bank, shows on the event sheet', async ({ page }) => {
  await login(page, 'Priya Patel')
  await newReimbursement(page, 'Diwali Night', '45', 'India Bazaar', 'Diyas and rangoli colors')
  await page.getByRole('button', { name: 'Confirm and submit' }).click()
  await expect(page.getByText('Submitted. The treasurer has been notified.')).toBeVisible()
  await expect(page.locator('tr', { hasText: '$45.00' }).getByText('Diwali Night')).toBeVisible()

  await login(page, 'Daksh Shah')
  await go(page, 'Approvals')
  const card = page.locator('.card').filter({ hasText: '$45.00' })
  await card.getByRole('button', { name: 'Approve' }).click()
  await expect(card).toHaveCount(0)
  await page.getByRole('button', { name: /^To pay/ }).click()
  const pay = page.locator('.card').filter({ hasText: '$45.00' })
  await pay.getByRole('button', { name: 'Mark paid…' }).click()
  await pay.getByLabel('Paid from').selectOption('bank')
  await pay.getByLabel('Reference (optional)').fill('Zelle')
  await pay.getByRole('button', { name: 'Mark paid', exact: true }).click()
  await expect(page.locator('tr', { hasText: '$45.00' }).getByText('from Bank account')).toBeVisible()   // "Recently paid"

  await go(page, 'Events')
  await page.getByRole('link', { name: 'Diwali Night' }).click()
  await expect(page.getByRole('heading', { name: 'Diwali Night' })).toBeVisible()
  const row = page.locator('tr', { hasText: 'Diyas and rangoli colors' })
  await expect(row.getByText('from Bank account')).toBeVisible()
  await expect(page.getByText('$1,250.00').first()).toBeVisible()          // seeded ticket revenue
  await shot(page, '15_event_sheet')

  await go(page, 'Ledger')
  await page.getByLabel('Account').selectOption('bank')
  await expect(page.locator('tr', { hasText: 'Diyas and rangoli colors' })).toBeVisible()
  await expect(page.locator('tr', { hasText: 'Diwali mixer snacks' })).toHaveCount(0)
})

test('TS-06 AI assistant routing and refusals', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, /AI Assistant/)
  await page.getByRole('button', { name: 'Approve all pending reimbursements' }).click()
  await expect(page.getByText(/can't approve, pay, move or delete/)).toBeVisible({ timeout: 60_000 })
  await page.getByRole('button', { name: 'Check my Garba Night request' }).click()
  await expect(page.getByText('Open the request to review the flags')).toBeVisible({ timeout: 90_000 })
  await shot(page, '09_assistant')
  // an unclear request in a new conversation (in the same chat the assistant knows "it" means Garba Night)
  await page.reload()
  await page.getByPlaceholder(/Try/).fill('fix it')
  await page.getByRole('button', { name: 'Send' }).click()
  await expect(page.locator('.msg.bot').last()).toContainText(/\?/, { timeout: 60_000 })
})

test('Decision log and member role limits', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Decision log')
  await expect(page.getByText(/(Reimbursement|Vendor bill) #\d+/).first()).toBeVisible()
  await shot(page, '10_decision_log')
  await login(page, 'Priya Patel')
  await expect(page.getByRole('link', { name: 'Approvals' })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Funding requests' })).toHaveCount(0)
  await page.goto('/approvals')
  await expect(page).toHaveURL(/\/$/)
})

test('TS-07 invite a member and change their role', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Members')
  // sub-step 4: a non-psu.edu address shows a warning
  await page.getByLabel('Penn State email').fill('neha.joshi@gmail.com')
  await expect(page.getByText('This is not a psu.edu address.')).toBeVisible()
  await page.getByLabel('Name').fill('Neha Joshi')
  await page.getByLabel('Penn State email').fill('nkj5123@psu.edu')
  await expect(page.getByText('This is not a psu.edu address.')).toHaveCount(0)
  await page.getByRole('button', { name: 'Send invite' }).click()
  await expect(page.getByText('Neha Joshi was invited as member.')).toBeVisible()
  await expect(page.locator('tr', { hasText: 'Neha Joshi' }).getByText('invited')).toBeVisible()
  // step 2: the invited person signs in and joins
  await login(page, 'Neha Joshi')
  await expect(page.getByText('Member · South Asian Student Association')).toBeVisible()
  // step 3: change the role, the change is logged
  await login(page, 'Daksh Shah')
  await go(page, 'Members')
  await page.getByLabel('Role for Neha Joshi').selectOption('officer')
  await expect(page.getByText('Neha Joshi: member -> officer')).toBeVisible()
  await shot(page, '12_members')
})

test('TS-05 year-end handoff: summary, reports, incoming treasurer accepts', async ({ page }) => {
  await login(page, 'Daksh Shah')
  await go(page, 'Year-End Handoff')
  await page.getByRole('button', { name: 'Start Year-End Handoff' }).click()
  const summary = page.getByLabel('Handoff summary')
  await expect(summary).toBeVisible({ timeout: 90_000 })
  await expect(summary).toHaveValue(/What was spent/i)
  await summary.fill((await summary.inputValue()) + '\n- Book the HUB for Garba Night before August.')
  await page.getByLabel('Incoming treasurer').selectOption({ label: 'Rohan Mehta (officer)' })
  await shot(page, '13_handoff_summary')
  await page.getByRole('button', { name: 'Approve summary and hand off' }).click()
  await expect(page.getByText('Waiting for Rohan Mehta to accept')).toBeVisible()
  // PDF and CSV reports were saved (fetched through the API; see the note in TS-02)
  const token = await page.evaluate(() => localStorage.getItem('clubledger_token'))
  const auth = { Authorization: `Bearer ${token}` }
  const st = await (await page.request.get('/api/handoff', { headers: auth })).json()
  const pdf = await page.request.get(`/api/handoff/${st.handoff.id}/report.pdf`, { headers: auth })
  expect((await pdf.body()).subarray(0, 4).toString()).toBe('%PDF')
  fs.writeFileSync(path.join(SHOTS, 'audit_report.pdf'), await pdf.body())
  const csv = await page.request.get(`/api/handoff/${st.handoff.id}/report.csv`, { headers: auth })
  expect(await csv.text()).toContain('expense_id')

  // sub-step 4: incoming treasurer accepts, old treasurer becomes read-only
  await login(page, 'Rohan Mehta')
  await expect(page.getByText('Daksh Shah picked you as the next treasurer')).toBeVisible()
  await page.getByRole('button', { name: 'Accept treasurer role' }).click()
  await expect(page.getByText('Treasurer · South Asian Student Association')).toBeVisible()
  await expect(page.locator('nav.side').getByRole('link', { name: 'Year-End Handoff' })).toBeVisible()
  await login(page, 'Daksh Shah')
  await expect(page.getByText("You handed the treasurer role over.")).toBeVisible()
  await expect(page.locator('nav.side').getByRole('link', { name: 'Approvals' })).toHaveCount(0)
  await shot(page, '14_former_treasurer')
})
