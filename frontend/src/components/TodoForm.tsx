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
