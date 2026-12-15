"""Things routes ask for: a database session, the logged-in user, a rate limit."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.models import User
from app.services import auth

SESSION_COOKIE = "todo_session"


def get_db(request: Request) -> Iterator[Session]:
    # One transaction per request: commit on success, roll back on any error.
    with request.app.state.session_factory.begin() as session:
        yield session


# scope="function" commits BEFORE the response is sent, so "success" means saved.
Database = Annotated[Session, Depends(get_db, scope="function")]


def current_user(request: Request, db: Database) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user = auth.user_for_token(db, token) if token else None
    if user is None:
        raise HTTPException(401, "You are not logged in.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def rate_limit(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    wait = request.app.state.rate_limiter.retry_after(f"{request.url.path}:{client}")
    if wait is not None:
        raise HTTPException(
            429, "Too many attempts. Try again shortly.", {"Retry-After": str(wait)}
        )
