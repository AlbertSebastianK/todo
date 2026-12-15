"""Every query here is limited to one user. Keep it that way."""

import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Todo


def create(
    db: Session, todo_id: uuid.UUID, user_id: uuid.UUID, description: str, due_at: datetime
) -> Todo | None:
    """Returns None if the id is already used."""
    statement = (
        insert(Todo)
        .values(id=todo_id, user_id=user_id, description=description, due_at=due_at)
        .on_conflict_do_nothing(index_elements=[Todo.id])
        .returning(Todo)
    )
    return db.scalars(statement).one_or_none()


def get(db: Session, todo_id: uuid.UUID, user_id: uuid.UUID) -> Todo | None:
    """Also returns soft-deleted todos."""
    statement = select(Todo).where(Todo.id == todo_id, Todo.user_id == user_id)
    return db.scalars(statement).one_or_none()


def list_page(
    db: Session, user_id: uuid.UUID, limit: int, after: tuple[datetime, uuid.UUID] | None
) -> Sequence[Todo]:
    statement = select(Todo).where(Todo.user_id == user_id, Todo.deleted_at.is_(None))
    if after:
        statement = statement.where(tuple_(Todo.created_at, Todo.id) > tuple_(*after))
    return db.scalars(statement.order_by(Todo.created_at, Todo.id).limit(limit)).all()


def set_done(db: Session, todo_id: uuid.UUID, user_id: uuid.UUID, is_done: bool) -> Todo | None:
    statement = (
        update(Todo)
        .where(Todo.id == todo_id, Todo.user_id == user_id, Todo.deleted_at.is_(None))
        .values(is_done=is_done)
        .returning(Todo)
    )
    return db.scalars(statement, execution_options={"populate_existing": True}).one_or_none()


def soft_delete(db: Session, todo_id: uuid.UUID, user_id: uuid.UUID) -> None:
    db.execute(
        update(Todo)
        .where(Todo.id == todo_id, Todo.user_id == user_id, Todo.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
