import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from app.api.deps import CurrentUser, Database
from app.models import Todo
from app.schemas.todo import TodoCreate, TodoList, TodoResponse, TodoUpdate
from app.services import todos

router = APIRouter(prefix="/todos", tags=["todos"])

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
NOT_FOUND = "No such todo."


@router.get("", response_model=TodoList)
def list_todos(
    user: CurrentUser,
    db: Database,
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    cursor: Annotated[str | None, Query(max_length=200)] = None,
) -> dict:
    try:
        items, next_cursor = todos.list_page(db, user.id, limit, cursor)
    except todos.InvalidCursor:
        raise HTTPException(422, "The cursor is not valid.") from None
    return {"items": items, "next_cursor": next_cursor}


@router.post("", status_code=201, response_model=TodoResponse)
def create_todo(body: TodoCreate, response: Response, user: CurrentUser, db: Database) -> Todo:
    try:
        todo, created = todos.create(db, user.id, body.id, body.description, body.due_at)
    except todos.IdAlreadyUsed:
        raise HTTPException(409, "That id is already used.") from None
    if not created:
        response.status_code = 200
    return todo


@router.patch("/{todo_id}", response_model=TodoResponse)
def update_todo(todo_id: uuid.UUID, body: TodoUpdate, user: CurrentUser, db: Database) -> Todo:
    try:
        return todos.set_done(db, user.id, todo_id, body.is_done)
    except todos.TodoNotFound:
        raise HTTPException(404, NOT_FOUND) from None


@router.delete("/{todo_id}", status_code=204)
def delete_todo(todo_id: uuid.UUID, user: CurrentUser, db: Database) -> None:
    try:
        todos.delete(db, user.id, todo_id)
    except todos.TodoNotFound:
        raise HTTPException(404, NOT_FOUND) from None
