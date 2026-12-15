"""Rules for registering and logging in."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import security
from app.models import User
from app.repositories import sessions, users


class UsernameTaken(Exception):
    pass


class InvalidCredentials(Exception):
    pass


def register(db: Session, username: str, password: str) -> User:
    user = users.create(db, username, security.hash_password(password))
    if user is None:
        raise UsernameTaken
    return user


def login(db: Session, username: str, password: str, ttl: timedelta) -> str:
    """Returns a new session token."""
    user = users.get_by_username(db, username)
    if not security.verify_password(password, user.password_hash if user else None):
        raise InvalidCredentials
    sessions.remove_expired(db, user.id)
    token = security.new_session_token()
    sessions.create(db, security.hash_token(token), user.id, datetime.now(UTC) + ttl)
    return token


def user_for_token(db: Session, token: str) -> User | None:
    return sessions.get_user(db, security.hash_token(token))


def logout(db: Session, token: str) -> None:
    sessions.remove(db, security.hash_token(token))
