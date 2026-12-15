import { request } from './client'

export interface Todo {
  id: string
  description: string
  due_at: string
  is_done: boolean
}

export type NewTodo = Pick<Todo, 'id' | 'description' | 'due_at'>

interface TodoPage {
  items: Todo[]
  next_cursor: string | null
}

export async function listTodos(): Promise<Todo[]> {
  const all: Todo[] = []
  let cursor: string | null = null
  do {
    const query: string = cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''
    const page: TodoPage = await request<TodoPage>('GET', `/todos?limit=100${query}`)
    all.push(...page.items)
    cursor = page.next_cursor
  } while (cursor)
  return all
}

export const createTodo = (todo: NewTodo) => request<Todo>('POST', '/todos', todo)

export const setDone = (id: string, isDone: boolean) =>
  request<Todo>('PATCH', `/todos/${id}`, { is_done: isDone })

export const deleteTodo = (id: string) => request<void>('DELETE', `/todos/${id}`)
