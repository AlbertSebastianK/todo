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
