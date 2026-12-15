import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
)

from app.models.todo import DESCRIPTION_MAX_LENGTH

EARLIEST_DUE = datetime(1900, 1, 2, tzinfo=UTC)
LATEST_DUE = datetime(2999, 12, 31, tzinfo=UTC)


def _storable_text(value: str) -> str:
    # NUL and unpaired surrogates cannot be stored in PostgreSQL.
    if any(c == "\x00" or "\ud800" <= c <= "\udfff" for c in value):
        raise ValueError("contains characters that cannot be stored")
    return value


def _must_be_text(value: object) -> object:
    if not isinstance(value, str):
        raise ValueError("must be a date and time with an offset, as text")
    return value


def _sensible_date(value: datetime) -> datetime:
    if not EARLIEST_DUE <= value <= LATEST_DUE:
        raise ValueError("the year must be between 1900 and 2999")
    return value


Description = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=DESCRIPTION_MAX_LENGTH),
    AfterValidator(_storable_text),
]
DueAt = Annotated[AwareDatetime, BeforeValidator(_must_be_text), AfterValidator(_sensible_date)]


class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    description: Description
    due_at: DueAt


class TodoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_done: StrictBool


class TodoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    description: str
    due_at: datetime
    is_done: bool
    created_at: datetime


class TodoList(BaseModel):
    items: list[TodoResponse]
    next_cursor: str | None = Field(description="Pass as ?cursor= to get the next page")
