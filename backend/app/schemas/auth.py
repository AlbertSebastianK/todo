import uuid
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr

from app.models.user import USERNAME_PATTERN

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128


def _lowercase(value: object) -> object:
    return value.lower() if isinstance(value, str) else value


Username = Annotated[str, BeforeValidator(_lowercase), Field(pattern=USERNAME_PATTERN)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: SecretStr = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: Username
    password: SecretStr = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
