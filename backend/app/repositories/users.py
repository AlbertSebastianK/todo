from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import User


def create(db: Session, username: str, password_hash: str) -> User | None:
    """Returns None if the username is taken. Safe when two requests race."""
    statement = (
        insert(User)
        .values(username=username, password_hash=password_hash)
        .on_conflict_do_nothing(index_elements=[User.username])
        .returning(User)
    )
    return db.scalars(statement).one_or_none()


def get_by_username(db: Session, username: str) -> User | None:
    return db.scalars(select(User).where(User.username == username)).one_or_none()
