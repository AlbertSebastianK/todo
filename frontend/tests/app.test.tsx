import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'

import { App } from '../src/App'
import { TodoForm } from '../src/components/TodoForm'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })

test('shows the login screen when not logged in', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(json(401, { detail: 'no' })))
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeTruthy()
})

test('says so when the server cannot be reached', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('offline')))
  render(<App />)
  expect((await screen.findByRole('alert')).textContent).toContain('Cannot reach the server')
})

test('keeps the text and reuses the id when saving fails', async () => {
  const onAdd = vi.fn().mockResolvedValueOnce(false).mockResolvedValueOnce(true)
  const user = userEvent.setup()
  render(<TodoForm onAdd={onAdd} />)
  const description = screen.getByLabelText<HTMLInputElement>('Description')
  fireEvent.change(screen.getByLabelText('Date'), { target: { value: '2026-12-20' } })
  fireEvent.change(screen.getByLabelText('Time'), { target: { value: '10:00' } })
  await user.type(description, 'buy milk')

  await user.click(screen.getByRole('button', { name: 'Add' }))
  expect(description.value).toBe('buy milk')

  await user.click(screen.getByRole('button', { name: 'Add' }))
  expect(description.value).toBe('')
  expect(onAdd.mock.calls[1][0].id).toBe(onAdd.mock.calls[0][0].id)
  expect(onAdd.mock.calls[0][0].due_at).toMatch(/Z$/)
})

test('does not delete when the answer to "are you sure" is no', async () => {
  const todo = { id: '1', description: 'keep me', due_at: '2026-12-20T10:00:00Z', is_done: false }
  const fetchMock = vi
    .fn()
    .mockImplementation(async (url: string) =>
      url.includes('/auth/me')
        ? json(200, { id: 'u', username: 'alice' })
        : json(200, { items: [todo], next_cursor: null }),
    )
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(window, 'confirm').mockReturnValue(false)
  render(<App />)

  await userEvent.click(await screen.findByRole('button', { name: 'Delete' }))
  expect(screen.getByText('keep me')).toBeTruthy()
  expect(fetchMock.mock.calls.every(([, options]) => options.method === 'GET')).toBe(true)
})
