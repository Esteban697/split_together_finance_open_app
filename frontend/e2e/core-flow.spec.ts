import { expect, test } from '@playwright/test'

const devToken = process.env.E2E_DEV_TOKEN

test.describe('mobile core flow', () => {
  test.skip(!devToken, 'E2E_DEV_TOKEN is required')

  test('sign in, create a group and add an expense', async ({ page }) => {
    const consoleErrors: string[] = []
    page.on('console', (message) => {
      if (message.type() === 'error') {
        consoleErrors.push(message.text())
      }
    })
    page.on('pageerror', (error) => consoleErrors.push(String(error)))

    await page.goto('/')
    await page.getByLabel('Development token').fill(devToken ?? '')
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
    await page.getByRole('heading', { name: 'Your shared expenses' }).waitFor()

    const groupName = `E2E Trip ${Date.now()}`
    const expenseDescription = 'E2E dinner'

    await page.getByRole('button', { name: 'New group', exact: true }).click()
    await page.getByLabel('Group name').fill(groupName)
    await page.getByRole('button', { name: 'Create group', exact: true }).click()
    await page.getByRole('heading', { name: groupName, exact: true }).waitFor()

    await page.getByRole('button', { name: 'Add expense', exact: true }).click()
    await page.getByRole('heading', { name: 'New expense', exact: true }).waitFor()
    await page.getByLabel('Description').fill(expenseDescription)
    await page.getByLabel('Amount (EUR)', { exact: true }).fill('12.50')
    await expect(page.getByText('Analyzing this expense…')).toBeVisible()
    await expect(page.getByText('Analyzing this expense…')).toBeHidden()
    await expect(page.getByRole('heading', { name: 'Suggestions' })).toBeVisible()
    await page.getByRole('button', { name: 'Create expense', exact: true }).click()
    await page.waitForURL(/\/groups\/[^?]+\?tab=expenses/)
    await page
      .getByRole('link')
      .filter({ hasText: expenseDescription })
      .first()
      .waitFor()

    const viewport = await page.evaluate(() => ({
      innerWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }))
    expect(viewport.scrollWidth).toBeLessThanOrEqual(viewport.innerWidth + 1)
    expect(consoleErrors).toEqual([])
  })

  test('invite a found user and accept on their device', async ({ browser, page }) => {
    const devTokenB = process.env.E2E_DEV_TOKEN_B
    test.skip(!devTokenB, 'E2E_DEV_TOKEN_B is required')
    const bobName = process.env.E2E_BOB_NAME ?? 'E2E Bob'

    const baseURL = process.env.E2E_BASE_URL ?? 'http://localhost:8080'

    async function signIn(target: typeof page, token: string) {
      await target.goto('/')
      await target.getByLabel('Development token').fill(token)
      await target.getByRole('button', { name: 'Sign in', exact: true }).click()
      await target
        .getByRole('heading', { name: 'Your shared expenses' })
        .waitFor()
    }

    const bobPage = await browser.newPage({
      baseURL,
      viewport: { width: 402, height: 874 },
      isMobile: true,
      hasTouch: true,
    })

    await signIn(bobPage, devTokenB ?? '')
    await signIn(page, devToken ?? '')

    const groupName = `E2E Invite ${Date.now()}`
    await page.getByRole('button', { name: 'New group', exact: true }).click()
    await page.getByLabel('Group name').fill(groupName)
    await page.getByRole('button', { name: 'Create group', exact: true }).click()
    await page.getByRole('heading', { name: groupName, exact: true }).waitFor()

    await page.getByRole('tab', { name: 'Members' }).click()
    await page.getByRole('button', { name: 'Invite more people' }).click()
    await page.waitForURL(/tab=settings#invite-people/)
    await page.getByLabel('Name or email').waitFor()

    const viewport = await page.evaluate(() => ({
      innerWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }))
    expect(viewport.scrollWidth).toBeLessThanOrEqual(viewport.innerWidth + 1)

    await page.setViewportSize({ width: 360, height: 800 })
    const narrowViewport = await page.evaluate(() => ({
      innerWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
    }))
    expect(narrowViewport.scrollWidth).toBeLessThanOrEqual(
      narrowViewport.innerWidth + 1,
    )

    await page.getByLabel('Name or email').fill(bobName)
    await page.getByText(bobName, { exact: true }).first().waitFor()
    await page.getByRole('button', { name: 'Invite', exact: true }).first().click()
    await page.getByText(`Invitation sent to ${bobName}.`).waitFor()

    await bobPage.reload()
    await bobPage.getByRole('heading', { name: 'Group invitations' }).waitFor()
    await bobPage.getByText(groupName, { exact: true }).waitFor()
    await bobPage.getByRole('button', { name: 'Accept', exact: true }).click()
    await bobPage.waitForURL(/\/groups\/[^?]+/)
    await bobPage.getByRole('heading', { name: groupName, exact: true }).waitFor()
  })
})
