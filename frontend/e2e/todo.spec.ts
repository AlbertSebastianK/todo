import { expect, test } from '@playwright/test'

test('register, add, mark done, delete and log out', async ({ page }) => {
  const username = `e2e_${Date.now()}`
  await page.goto('/')
  await page.getByRole('button', { name: 'Create an account' }).click()
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill('a-long-test-password')
  await page.getByRole('button', { name: 'Register' }).click()
  await expect(page.getByRole('heading', { name: `Todos of ${username}` })).toBeVisible()

  await page.getByLabel('Date').fill('2026-12-20')
  await page.getByLabel('Time').fill('10:30')
  await page.getByLabel('Description').fill('buy milk')
  await page.getByRole('button', { name: 'Add' }).click()
  const done = page.getByRole('checkbox', { name: 'Done: buy milk' })
  await expect(done).not.toBeChecked()

  await done.click()
  await expect(done).toBeChecked()
  await page.reload()
  await expect(done).toBeChecked() // it was really saved

  page.on('dialog', (dialog) => void dialog.accept())
  await page.getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('No todos yet.')).toBeVisible()

  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page.getByRole('heading', { name: 'Log in' })).toBeVisible()
})
