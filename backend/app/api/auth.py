from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.api.deps import SESSION_COOKIE, CurrentUser, Database, rate_limit
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"])


def _cookie_options(request: Request) -> dict:
    return {
        "path": "/api",
        "httponly": True,
        "samesite": "lax",
        "secure": request.app.state.settings.cookie_secure,
    }


@router.post(
    "/register",
    status_code=201,
    response_model=UserResponse,
    dependencies=[Depends(rate_limit)],
)
def register(body: RegisterRequest, db: Database) -> User:
    try:
        return auth.register(db, body.username, body.password.get_secret_value())
    except auth.UsernameTaken:
        raise HTTPException(409, "That username is taken.") from None


@router.post("/login", status_code=204, dependencies=[Depends(rate_limit)])
def login(body: LoginRequest, request: Request, response: Response, db: Database) -> None:
    ttl = timedelta(days=request.app.state.settings.session_ttl_days)
    try:
        token = auth.login(db, body.username, body.password.get_secret_value(), ttl)
    except auth.InvalidCredentials:
        raise HTTPException(401, "Wrong username or password.") from None
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(ttl.total_seconds()),
        **_cookie_options(request),
    )


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Database) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        auth.logout(db, token)
    response.delete_cookie(SESSION_COOKIE, **_cookie_options(request))


@router.get("/me", response_model=UserResponse)
def me(user: CurrentUser) -> User:
    return user
