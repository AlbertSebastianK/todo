import { useCallback, useEffect, useState } from 'react'

import { logout, type User } from '../api/auth'
import { ApiError, errorMessage } from '../api/client'
import { createTodo, deleteTodo, listTodos, setDone, type NewTodo, type Todo } from '../api/todos'
import { TodoForm } from '../components/TodoForm'
import { TodoList } from '../components/TodoList'

interface Props {
  user: User
  onLoggedOut: () => void
}

export function TodosPage({ user, onLoggedOut }: Props) {
  const [todos, setTodos] = useState<Todo[] | null>(null)
  const [busyIds, setBusyIds] = useState<ReadonlySet<string>>(new Set())
  const [error, setError] = useState('')

  const failed = useCallback(
    (caught: unknown) => {
      // 401 means the session ended, so go back to the login screen.
      if (caught instanceof ApiError && caught.status === 401) onLoggedOut()
      else setError(errorMessage(caught))
    },
    [onLoggedOut],
  )

  const load = useCallback(async () => {
    setError('')
    try {
      setTodos(await listTodos())
    } catch (caught) {
      failed(caught)
    }
  }, [failed])

  useEffect(() => {
    void load()
  }, [load])

  async function add(todo: NewTodo): Promise<boolean> {
    setError('')
    try {
      const saved = await createTodo(todo)
      setTodos((list) => [...(list ?? []).filter((t) => t.id !== saved.id), saved])
      return true
    } catch (caught) {
      failed(caught)
      return false
    }
  }

  async function whileBusy(id: string, action: () => Promise<void>) {
    setError('')
    setBusyIds((ids) => new Set(ids).add(id))
    try {
      await action()
    } catch (caught) {
      failed(caught)
    } finally {
      setBusyIds((ids) => new Set([...ids].filter((other) => other !== id)))
    }
  }

  const toggle = (todo: Todo) =>
    whileBusy(todo.id, async () => {
      const saved = await setDone(todo.id, !todo.is_done)
      setTodos((list) => list!.map((t) => (t.id === saved.id ? saved : t)))
    })

  function remove(todo: Todo) {
    if (!window.confirm(`Delete "${todo.description}"? Are you sure?`)) return
    void whileBusy(todo.id, async () => {
      await deleteTodo(todo.id)
      setTodos((list) => list!.filter((t) => t.id !== todo.id))
    })
  }

  async function signOut() {
    try {
      await logout()
      onLoggedOut()
    } catch (caught) {
      failed(caught)
    }
  }

  return (
    <main>
      <div className="row">
        <h1>Todos of {user.username}</h1>
        <button onClick={() => void signOut()}>Log out</button>
      </div>
      {/* The form appears once the list has loaded, so a late load cannot hide a new todo. */}
      {todos && <TodoForm onAdd={add} />}
      {error && <p role="alert" className="error">{error}</p>}
      {todos ? (
        <TodoList todos={todos} busyIds={busyIds} onToggle={toggle} onDelete={remove} />
      ) : error ? (
        <button onClick={() => void load()}>Try again</button>
      ) : (
        <p>Loading…</p>
      )}
    </main>
  )
}
