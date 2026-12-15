# Guide 3: The frontend

Read `01-overview.md` first. Login and cookies are explained in `02-backend-and-database.md`.

## Contents

1. [How a web page works](#1-how-a-web-page-works)
2. [JavaScript and TypeScript you need](#2-javascript-and-typescript-you-need)
3. [Node, npm and Vite](#3-node-npm-and-vite)
4. [React ideas](#4-react-ideas)
5. [The files, in reading order](#5-the-files-in-reading-order)
6. [Journeys through the app](#6-journeys-through-the-app)
7. [Browser developer tools](#7-browser-developer-tools)
8. [Frontend security](#8-frontend-security)
9. [Tests](#9-tests)
10. [Commands and exercises](#10-commands-and-exercises)

## 1. How a web page works

| Language | Job | Comparison |
|---|---|---|
| **HTML** | Structure: headings, inputs, buttons | The walls |
| **CSS** | Appearance | The paint |
| **JavaScript** | Behaviour | The electricity |

The browser turns HTML into a tree of objects called the **DOM**. Changing the DOM changes what you see.

This is a **single page application**: the server sends one nearly empty page, and JavaScript builds every screen inside it. Changing screens does not reload the page; only data travels, as JSON.

`frontend/index.html`

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Todo</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

`<div id="root">` is the empty box React fills. `viewport` makes the page fit a phone.

## 2. JavaScript and TypeScript you need

| Syntax | Meaning |
|---|---|
| `const x = 1`, `let y = 2` | A name that cannot / can be reassigned |
| `(a) => a + 1` | An **arrow function** |
| `` `Hello ${name}` `` | Text with values inside |
| `{ id, name }` | An object |
| `[...list, item]` | A new list: the old items plus one |
| `list.map(f)`, `list.filter(f)` | Transform each item / keep some |
| `a ?? b` | `a`, unless it is missing, then `b` |
| `a?.b` | `b` if `a` exists |
| `cond ? a : b` | Choose between two |
| `import` / `export` | Share code between files |

### Promises, async and await

Talking to a server takes time. A **promise** is a value that will arrive later. `await` pauses *that function* until it does, while the page stays responsive.

```ts
async function load() {
  try {
    const todos = await listTodos()
  } catch (error) {
    // runs if it failed
  }
}
```

### TypeScript

**TypeScript** is JavaScript with types. The tool `tsc` checks them before anything runs.

```ts
interface Todo { id: string; is_done: boolean }   // the shape of an object
let user: User | null                              // a User, or nothing
```

Types disappear when the code runs. They protect the programmer, not the server: data arriving from the network is not checked by them.

`frontend/tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2023", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noEmit": true,
    "skipLibCheck": true,
    "types": ["vite/client"]
  },
  "include": ["src", "tests"]
}
```

`strict` turns on careful checking; `noEmit` means check only, because Vite does the converting; `jsx: react-jsx` allows HTML-like syntax in `.tsx` files.

## 3. Node, npm and Vite

Browsers run JavaScript. **Node.js** runs it outside a browser, which the development tools need. **nvm** installs the version named in `.nvmrc`. **npm** installs packages.

`frontend/package.json`

```json
{
  "name": "todo-frontend",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "engines": {
    "node": ">=22.12.0"
  },
  "scripts": {
    "start": "vite",
    "typecheck": "tsc",
    "build": "tsc && vite build",
    "test": "vitest run",
    "test:e2e": "playwright test"
  },
  "dependencies": {
    "react": "19.3.1",
    "react-dom": "19.3.1"
  },
  "devDependencies": {
    "@playwright/test": "1.66.0",
    "@testing-library/dom": "10.4.2",
    "@testing-library/react": "16.3.3",
    "@testing-library/user-event": "14.6.15",
    "@types/react": "19.3.4",
    "@types/react-dom": "19.3.0",
    "@vitejs/plugin-react": "6.3.1",
    "jsdom": "31.3.0",
    "typescript": "7.0.2",
    "vite": "8.4.3",
    "vitest": "5.1.2"
  }
}
```

`scripts` are shortcuts: `npm start` runs `vite`. `dependencies` are used by the app itself; `devDependencies` only while working on it. `npm ci` installs exactly what `package-lock.json` records; `npm install` may change it.

### Vite, the dev server

Vite serves your files, converts TypeScript for the browser and updates the page as soon as you save (**hot reload**).

`frontend/vite.config.ts`

```ts
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

export default defineConfig(({ mode }) => {
  // '' loads every variable for this file only. Nothing is exposed to the browser.
  const env = loadEnv(mode, import.meta.dirname, '')
  const required = (name: string): string => {
    const value = env[name]
    if (!value) throw new Error(`${name} is not set. Copy .env.example to .env.`)
    return value
  }

  return {
    plugins: [react()],
    // Only needed to run the dev server, not to build.
    server:
      mode === 'development'
        ? {
            host: required('FRONTEND_HOST'),
            port: Number(required('FRONTEND_PORT')),
            strictPort: true,
            proxy: { '/api': { target: required('BACKEND_URL') } },
          }
        : undefined,
  }
})
```

### The proxy

```text
browser -> http://127.0.0.1:5173/api/v1/todos -> Vite -> http://127.0.0.1:8000/api/v1/todos
```

The browser sees **one origin** for both page and API, so cookies work and no CORS rules are needed. In a real deployment a web server such as Nginx plays this role.

`.env` holds `FRONTEND_HOST`, `FRONTEND_PORT` and `BACKEND_URL`. `strictPort` makes Vite fail rather than quietly choose another port, which the backend would not trust.

**The dev server is not for production.** `npm run build` creates plain files in `dist/` for a real web server.

## 4. React ideas

React's main idea: **you describe what the screen should look like for the current data, and React updates the DOM.**

| Idea | Meaning |
|---|---|
| **Component** | A function returning a piece of screen |
| **JSX** | HTML-like syntax inside JavaScript; `{ }` inserts a value |
| **Props** | Values a parent passes to a child |
| **State** (`useState`) | A component's memory; changing it redraws |
| **Effect** (`useEffect`) | Code to run after the screen appears, such as loading data |
| **Ref** (`useRef`) | A value remembered **without** redrawing |
| **`useCallback`** | Keeps the same function between redraws |
| **`key`** | Tells React which list item is which |

```tsx
const [count, setCount] = useState(0)
return <button onClick={() => setCount(count + 1)}>Clicked {count}</button>
```

Never change state directly; give a new value. Data flows **down** through props, and events flow **up** through functions passed as props.

### The component tree

```text
App
├── LoginPage
│   └── AuthForm
└── TodosPage
    ├── TodoForm
    └── TodoList
```

**Pages** hold data and actions; **components** display and collect input.

## 5. The files, in reading order

### 5.1 Starting

`frontend/src/main.tsx`

```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { App } from './App'
import './styles.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
```

`StrictMode` helps find mistakes during development by running effects twice, so you may see two identical requests in the Network tab. That does not happen in a built version.

`frontend/src/App.tsx`

```tsx
import { useCallback, useEffect, useState } from 'react'

import { getMe, type User } from './api/auth'
import { ApiError, errorMessage } from './api/client'
import { LoginPage } from './pages/LoginPage'
import { TodosPage } from './pages/TodosPage'

export function App() {
  // undefined: still checking. null: logged out.
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [error, setError] = useState('')

  const checkLogin = useCallback(async () => {
    setError('')
    try {
      setUser(await getMe())
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 401) setUser(null)
      else setError(errorMessage(caught))
    }
  }, [])

  useEffect(() => {
    void checkLogin()
  }, [checkLogin])

  const loggedOut = useCallback(() => setUser(null), [])

  if (error) {
    return (
      <main>
        <p role="alert" className="error">{error}</p>
        <button onClick={() => void checkLogin()}>Try again</button>
      </main>
    )
  }
  if (user === undefined) return <p>Loading…</p>
  if (user === null) return <LoginPage onLogin={checkLogin} />
  // key: a different user never sees the previous user's list.
  return <TodosPage key={user.id} user={user} onLoggedOut={loggedOut} />
}
```

`user` has three values with three meanings: `undefined` (still asking), `null` (logged out), an object (logged in). The page cannot read the `HttpOnly` cookie, so it **asks the server** who you are with `/auth/me`.

### 5.2 Talking to the server

`frontend/src/api/client.ts`

```ts
// The only place that talks to the server.

const BASE = '/api/v1'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

interface Problem {
  detail?: string
  errors?: { field: string; message: string }[]
}

async function toError(response: Response): Promise<ApiError> {
  const problem: Problem = await response.json().catch(() => ({}))
  let message = problem.detail ?? 'The server is not available. Try again.'
  if (problem.errors) {
    message = problem.errors
      .map((e) => `${e.field.replace('body.', '')}: ${e.message}`)
      .join('. ')
  }
  return new ApiError(response.status, message)
}

export async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE + path, {
      method,
      credentials: 'same-origin',
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: AbortSignal.timeout(15_000),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check that it is running.')
  }
  if (!response.ok) throw await toError(response)
  return (response.status === 204 ? undefined : await response.json()) as T
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Something went wrong.'
}
```

| Part | Meaning |
|---|---|
| `fetch` | The browser's function for HTTP requests |
| `credentials: 'same-origin'` | Send cookies to our own origin |
| `Content-Type` | Says the body is JSON |
| `JSON.stringify` | Object to text |
| `AbortSignal.timeout(15_000)` | Give up after 15 seconds |
| `response.ok` | True for any 2xx status |
| `ApiError` | One error type with a status and a readable message |
| `request<T>` | `T` says what type of data the caller expects |

`fetch` only fails by itself when it cannot reach the server. A `401` or `500` is a normal response, so it must be checked.

`frontend/src/api/auth.ts`

```ts
import { request } from './client'

export interface User {
  id: string
  username: string
}

export const getMe = () => request<User>('GET', '/auth/me')

export const register = (username: string, password: string) =>
  request<User>('POST', '/auth/register', { username, password })

export const login = (username: string, password: string) =>
  request<void>('POST', '/auth/login', { username, password })

export const logout = () => request<void>('POST', '/auth/logout')
```

`frontend/src/api/todos.ts`

```ts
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
```

One small function per API route. If the API changes, you change one place. `listTodos` keeps following `next_cursor` until it is `null`.

### 5.3 Logging in

`frontend/src/pages/LoginPage.tsx`

```tsx
import { useState } from 'react'

import { login, register } from '../api/auth'
import { errorMessage } from '../api/client'
import { AuthForm } from '../components/AuthForm'

export function LoginPage({ onLogin }: { onLogin: () => void }) {
  const [registering, setRegistering] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(username: string, password: string) {
    setBusy(true)
    setError('')
    try {
      if (registering) await register(username, password)
      await login(username, password)
      onLogin()
    } catch (caught) {
      setError(errorMessage(caught))
      setBusy(false)
    }
  }

  return (
    <main>
      <h1>{registering ? 'Register' : 'Log in'}</h1>
      <AuthForm registering={registering} busy={busy} onSubmit={submit} />
      {error && <p role="alert" className="error">{error}</p>}
      <p>
        <button
          type="button"
          disabled={busy}
          onClick={() => {
            setRegistering(!registering)
            setError('')
          }}
        >
          {registering ? 'I already have an account' : 'Create an account'}
        </button>
      </p>
    </main>
  )
}
```

`frontend/src/components/AuthForm.tsx`

```tsx
import { useState, type FormEvent } from 'react'

interface Props {
  registering: boolean
  busy: boolean
  onSubmit: (username: string, password: string) => void
}

export function AuthForm({ registering, busy, onSubmit }: Props) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    onSubmit(username, password)
  }

  // These limits help the user. The server enforces the real rules.
  return (
    <form onSubmit={submit}>
      <label>
        Username
        <input
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
          required
          maxLength={30}
          pattern={registering ? '[A-Za-z0-9_]{3,30}' : undefined}
          title="3 to 30 letters, numbers or _"
        />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={registering ? 'new-password' : 'current-password'}
          required
          minLength={registering ? 12 : undefined}
          maxLength={128}
        />
      </label>
      <button disabled={busy}>{registering ? 'Register' : 'Log in'}</button>
    </form>
  )
}
```

`event.preventDefault()` stops the browser's old habit of reloading the page on submit. An input whose value comes from state and updates it on `onChange` is a **controlled input**. `type="password"` hides the characters; `autoComplete` helps password managers.

### 5.4 The todo screen

`frontend/src/pages/TodosPage.tsx`

```tsx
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
```

- `todos` is `null` while loading, and then a list.
- `busyIds` disables a row's controls while its request runs, preventing double clicks.
- `whileBusy` is shared by toggle and delete, so the pattern is written once.
- The screen changes **after** the server confirms, so it never shows something that was not saved.
- `window.confirm` asks "Are you sure?".

`frontend/src/components/TodoForm.tsx`

```tsx
import { useRef, useState, type FormEvent } from 'react'

import type { NewTodo } from '../api/todos'

interface Props {
  // Returns true once the server has saved the todo.
  onAdd: (todo: NewTodo) => Promise<boolean>
}

export function TodoForm({ onAdd }: Props) {
  const [date, setDate] = useState('')
  const [time, setTime] = useState('')
  const [description, setDescription] = useState('')
  const [saving, setSaving] = useState(false)
  // Kept until saved, so pressing Add again after a failure cannot create a duplicate.
  const pendingId = useRef<string | null>(null)

  function changed(set: (value: string) => void) {
    return (event: { target: { value: string } }) => {
      pendingId.current = null // different content is a different todo
      set(event.target.value)
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    pendingId.current ??= crypto.randomUUID()
    const saved = await onAdd({
      id: pendingId.current,
      description,
      // Local date and time, converted to an exact moment with an offset.
      due_at: new Date(`${date}T${time}`).toISOString(),
    })
    if (saved) {
      pendingId.current = null
      setDate('')
      setTime('')
      setDescription('')
    }
    setSaving(false)
  }

  return (
    <form onSubmit={submit}>
      <label>
        Date
        <input type="date" value={date} onChange={changed(setDate)} required
          min="1900-01-02" max="2999-12-30" />
      </label>
      <label>
        Time
        <input type="time" value={time} onChange={changed(setTime)} required />
      </label>
      <label>
        Description
        <input value={description} onChange={changed(setDescription)} required
          maxLength={500} pattern=".*\S.*" />
      </label>
      <button disabled={saving}>{saving ? 'Saving…' : 'Add'}</button>
    </form>
  )
}
```

`pendingId` is the heart of safe retries: created on the first attempt, reused if it failed, discarded if you change the text or it succeeds. `??=` means "set it only if empty". `new Date("2026-12-20T10:00")` is read as **your local time**, and `toISOString()` writes the same moment in UTC.

`frontend/src/components/TodoList.tsx`

```tsx
import type { Todo } from '../api/todos'

interface Props {
  todos: Todo[]
  busyIds: ReadonlySet<string>
  onToggle: (todo: Todo) => void
  onDelete: (todo: Todo) => void
}

const dateFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export function TodoList({ todos, busyIds, onToggle, onDelete }: Props) {
  if (todos.length === 0) return <p>No todos yet.</p>
  return (
    <ul>
      {todos.map((todo) => (
        <li key={todo.id}>
          <input
            type="checkbox"
            checked={todo.is_done}
            disabled={busyIds.has(todo.id)}
            onChange={() => onToggle(todo)}
            aria-label={`Done: ${todo.description}`}
          />
          <span className={todo.is_done ? 'description done' : 'description'}>
            {todo.description}
          </span>
          <time dateTime={todo.due_at}>{dateFormat.format(new Date(todo.due_at))}</time>
          <button disabled={busyIds.has(todo.id)} onClick={() => onDelete(todo)}>
            Delete
          </button>
        </li>
      ))}
    </ul>
  )
}
```

`Intl.DateTimeFormat` shows the moment in your own language and time zone. `aria-label` names the checkbox for screen readers, and tests find it by that name.

`frontend/src/styles.css`

```css
body {
  font-family: system-ui, sans-serif;
  max-width: 40rem;
  margin: 2rem auto;
  padding: 0 1rem;
}

form,
.row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  align-items: end;
}

label {
  display: flex;
  flex-direction: column;
  font-size: 0.875rem;
}

ul {
  list-style: none;
  padding: 0;
}

li {
  display: flex;
  gap: 0.75rem;
  align-items: center;
  padding: 0.5rem 0;
  border-bottom: 1px solid #ddd;
}

.description {
  flex: 1;
  overflow-wrap: anywhere;
}

.done {
  text-decoration: line-through;
}

.error {
  color: #b00020;
  width: 100%;
}
```

## 6. Journeys through the app

**Opening the page:** `main.tsx` → `App` → `GET /auth/me` → `401` → `LoginPage`.

**Registering:** `AuthForm` → `LoginPage.submit` → `POST /auth/register` → `POST /auth/login` (cookie set) → `onLogin` → `GET /auth/me` → `TodosPage` → `GET /todos`.

**Marking done:** checkbox → `toggle` → row disabled → `PATCH /todos/{id}` → list updated → row enabled.

**Session expired:** any request returns `401` → `onLoggedOut` → login screen.

**Backend stopped:** the Vite proxy cannot forward, so you see "The server is not available" or "Cannot reach the server", and your typed text stays.

## 7. Browser developer tools

Press **F12**. These are a DevOps person's everyday tools too.

| Tab | Use it to |
|---|---|
| **Elements** / Inspector | See and try changes to the HTML and CSS |
| **Console** | Read errors; run JavaScript |
| **Network** | See every request: method, status, headers, body, time |
| **Application** (Chrome) / **Storage** (Firefox) | See cookies and stored data |

Try this:

1. Open **Network**, tick **Preserve log**, and add a todo.
2. Click the `todos` request: **Headers** shows `POST`, `201`, `Origin`, `Cookie` and `x-request-id`. **Payload** shows your JSON; note `due_at` in UTC.
3. Find that `x-request-id` in the backend's terminal. You have traced one request through the whole system.
4. Stop the backend and add a todo. See what the page and the Network tab say.

## 8. Frontend security

- **Everything here is public and changeable.** Anyone can edit the page in their browser. Form limits are for convenience; the backend enforces the real rules.
- **No secrets** in frontend code or its `.env`.
- **No tokens in `localStorage`.** Any script could read them; the `HttpOnly` cookie cannot be read.
- React inserts text safely. Avoid `dangerouslySetInnerHTML`.
- Each package is someone else's code. Keep them few, pinned, and check with `npm audit`.

## 9. Tests

### Screen tests (Vitest with Testing Library)

They draw components in a pretend browser (**jsdom**) and replace `fetch` with a fake (a **mock**), so no server is needed. They find things as a user would: by label and button name.

`frontend/tests/app.test.tsx`

```tsx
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
```

`frontend/vitest.config.ts`

```ts
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    include: ['tests/**/*.test.tsx'],
  },
})
```

### End-to-end test (Playwright)

A real browser drives the real app.

`frontend/e2e/todo.spec.ts`

```ts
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
```

`frontend/playwright.config.ts`

```ts
// End-to-end test: real browser, real frontend, real backend, TEST database.
import { defineConfig } from '@playwright/test'

// Own ports, so it never touches the app you are running.
const API = 'http://127.0.0.1:8001'
const WEB = 'http://127.0.0.1:5174'

export default defineConfig({
  testDir: 'e2e',
  use: { baseURL: WEB },
  webServer: [
    {
      command: '.venv/bin/python -m tests.e2e_server',
      cwd: '../backend',
      env: { PORT: '8001', ALLOWED_ORIGINS: WEB },
      url: `${API}/api/v1/health/ready`,
    },
    {
      command: 'npm start',
      env: { FRONTEND_HOST: '127.0.0.1', FRONTEND_PORT: '5174', BACKEND_URL: API },
      url: WEB,
    },
  ],
})
```

It starts its own backend (port 8001, using `todo_test`) and frontend (5174), so your data is untouched.

## 10. Commands and exercises

```bash
npm ci               # install
npm start            # run for development
npm run typecheck    # check types
npm test             # screen tests
npm run test:e2e     # browser test
npm run build        # production files
npm audit            # known vulnerabilities in packages
```

**Exercises** (commit first, so you can undo with `git restore`):

1. Change the heading "Todos of ..." and watch hot reload. Which tests break?
2. Add `console.log(todo)` in `add`, and find the output in the Console.
3. Make the password field require 16 characters only in the form. Then register with 12 using `curl`. Why does it work?
4. Change `is_done` to `done` in the `Todo` interface and run `npm run typecheck`.
