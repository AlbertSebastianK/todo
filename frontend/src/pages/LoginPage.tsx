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
