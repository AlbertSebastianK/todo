"""Rules for todos."""

import base64
import json
import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Todo
from app.repositories import todos


class IdAlreadyUsed(Exception):
    pass


class TodoNotFound(Exception):
    pass


class InvalidCursor(Exception):
    pass


def create(
    db: Session, user_id: uuid.UUID, todo_id: uuid.UUID, description: str, due_at: datetime
) -> tuple[Todo, bool]:
    """Returns the todo and whether it is new. A repeated request is not an error."""
    todo = todos.create(db, todo_id, user_id, description, due_at)
    if todo:
        return todo, True
    existing = todos.get(db, todo_id, user_id)
    if (
        existing
        and existing.deleted_at is None
        and existing.description == description
        and existing.due_at == due_at
    ):
        return existing, False
    raise IdAlreadyUsed


def _encode_cursor(todo: Todo) -> str:
    raw = json.dumps([todo.created_at.isoformat(), str(todo.id)])
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        created_at, todo_id = json.loads(base64.urlsafe_b64decode(cursor.encode()))
        when = datetime.fromisoformat(created_at)
        if when.tzinfo is None:
            raise ValueError
        return when, uuid.UUID(todo_id)
    except (ValueError, TypeError, AttributeError, RecursionError):
        raise InvalidCursor from None


def list_page(
    db: Session, user_id: uuid.UUID, limit: int, cursor: str | None
) -> tuple[Sequence[Todo], str | None]:
    after = _decode_cursor(cursor) if cursor else None
    # One extra row tells us whether there is another page.
    rows = todos.list_page(db, user_id, limit + 1, after)
    page = rows[:limit]
    return page, _encode_cursor(page[-1]) if len(rows) > limit else None


def set_done(db: Session, user_id: uuid.UUID, todo_id: uuid.UUID, is_done: bool) -> Todo:
    todo = todos.set_done(db, todo_id, user_id, is_done)
    if todo is None:
        raise TodoNotFound
    return todo


def delete(db: Session, user_id: uuid.UUID, todo_id: uuid.UUID) -> None:
    if todos.get(db, todo_id, user_id) is None:
        raise TodoNotFound
    todos.soft_delete(db, todo_id, user_id)  # does nothing if already deleted
