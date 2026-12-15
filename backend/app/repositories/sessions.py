import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import User, UserSession


def create(db: Session, token_hash: bytes, user_id: uuid.UUID, expires_at: datetime) -> None:
    db.add(UserSession(token_hash=token_hash, user_id=user_id, expires_at=expires_at))


def get_user(db: Session, token_hash: bytes) -> User | None:
    statement = (
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == token_hash, UserSession.expires_at > func.now())
    )
    return db.scalars(statement).one_or_none()


def remove(db: Session, token_hash: bytes) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == token_hash))


def remove_expired(db: Session, user_id: uuid.UUID) -> None:
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id, UserSession.expires_at <= func.now()
        )
    )
