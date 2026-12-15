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
