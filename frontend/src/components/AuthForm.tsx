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
