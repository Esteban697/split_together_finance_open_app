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
})
