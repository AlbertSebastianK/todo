# Guide 2: Backend, database and login

Read `01-overview.md` first.

## Contents

**Part A, database**
1. [What a database is](#1-what-a-database-is)
2. [SQL basics on your own tables](#2-sql-basics-on-your-own-tables)
3. [Database users and permissions](#3-database-users-and-permissions)
4. [Your three tables](#4-your-three-tables)
5. [SQLAlchemy, the ORM](#5-sqlalchemy-the-orm)
6. [Alembic migrations](#6-alembic-migrations)

**Part B, backend**

7. [Python ideas you need](#7-python-ideas-you-need)
8. [Settings and startup](#8-settings-and-startup)
9. [The layers](#9-the-layers)
10. [What happens to every request](#10-what-happens-to-every-request)

**Part C, login and security**

11. [Three questions](#11-three-questions)
12. [Storing passwords](#12-storing-passwords)
13. [If the database leaks](#13-if-the-database-leaks)
14. [Staying logged in: sessions and cookies](#14-staying-logged-in-sessions-and-cookies)
15. [Seeing the cookie in your browser](#15-seeing-the-cookie-in-your-browser)
16. [The login code](#16-the-login-code)
17. [Authorization: your todos only](#17-authorization-your-todos-only)
18. [Attacks and defences](#18-attacks-and-defences)

**Part D, the rest**

19. [Todo features](#19-todo-features)
20. [Errors and logging](#20-errors-and-logging)
21. [Tests](#21-tests)
22. [Try it yourself](#22-try-it-yourself)

---

# Part A: the database

## 1. What a database is

A **database** keeps data so that it survives restarts, can be searched quickly, can be used by many requests at once and stays consistent. A text file does none of that well.

PostgreSQL is a **relational** database **server**: a service that holds data in tables and answers **SQL** requests.

| Word | Meaning | Spreadsheet comparison |
|---|---|---|
| Table | A collection of one kind of thing | A sheet |
| Column | One property, with a **type** | A column |
| Row | One item | A line |
| Schema | A named group of tables (`public` here) | A tab group |
| Primary key | Column that identifies each row uniquely | A unique row number |
| Foreign key | Column that must point to a row in another table | A checked reference |
| Constraint | A rule every row must satisfy | Cell validation that cannot be skipped |
| Index | A sorted lookup to find rows fast | The index of a book |

### Types used here

| Type | Holds |
|---|---|
| `uuid` | A 128 bit id such as `11db558a-70ee-4d77-be8f-20532fe1363c` |
| `text` | Text of any length |
| `bytea` | Raw bytes |
| `boolean` | `true` or `false` |
| `timestamptz` | An exact moment |

**Why UUIDs and not 1, 2, 3?** They can be created anywhere without asking the database (the browser makes todo ids), and they cannot be guessed by counting.

`NULL` means "no value". `NOT NULL` forbids it.

### Transactions and ACID

A **transaction** is a group of changes that succeed together or not at all. `BEGIN` starts it, `COMMIT` keeps it, `ROLLBACK` cancels it.

| Letter | Promise |
|---|---|
| **A**tomicity | All or nothing |
| **C**onsistency | Constraints always hold |
| **I**solation | Concurrent transactions do not see each other's half-done work |
| **D**urability | Once committed, it survives a crash |

PostgreSQL achieves durability by writing a **write-ahead log (WAL)** to disk before confirming a commit, and replaying it after a crash.

## 2. SQL basics on your own tables

Open a database prompt:

```bash
sudo -u postgres psql -d todo
```

| psql command | Shows |
|---|---|
| `\l` | Databases |
| `\dt` | Tables |
| `\d todos` | Columns, indexes and constraints of a table |
| `\du` | Users (roles) |
| `\dp` | Who has which rights |
| `\x` | Toggle one-field-per-line display |
| `\q` | Quit |

The four basic operations are called **CRUD**:

```sql
-- Create
INSERT INTO todos (id, user_id, description, due_at) VALUES (...);
-- Read
SELECT description, due_at, is_done FROM todos WHERE deleted_at IS NULL ORDER BY created_at;
-- Update
UPDATE todos SET is_done = true WHERE id = '...';
-- Delete
DELETE FROM todos WHERE id = '...';
```

`WHERE` chooses rows. **An `UPDATE` or `DELETE` without `WHERE` hits every row.** As a superuser you can do anything, so while exploring, only use `SELECT`.

A **join** combines tables through keys:

```sql
SELECT u.username, t.description
FROM todos t
JOIN users u ON u.id = t.user_id;
```

## 3. Database users and permissions

PostgreSQL has its own users, called **roles**, separate from Ubuntu users.

| Role | Used by | Rights |
|---|---|---|
| `postgres` | You, with `sudo`, for setup and restore | Everything (**superuser**) |
| `todo_owner` | Alembic | Owns the tables: create, alter, drop |
| `todo_app` | The running backend | Read and write rows only |
| `todo_backup` | The backup job | Read only |

**Why not one user?** Suppose an attacker tricks the backend into running their SQL. With `todo_app` they still cannot drop a table, permanently delete todos or read other databases. This is **least privilege**.

Exact rights of `todo_app`:

| Table | SELECT | INSERT | UPDATE | DELETE |
|---|---|---|---|---|
| `users` | yes | yes | no | no |
| `sessions` | yes | yes | no | yes (logout) |
| `todos` | yes | yes | yes | no (soft delete) |
| `alembic_version` | yes | no | no | no |

### How PostgreSQL checks who you are

The file `pg_hba.conf` decides, by how you connect:

| Connection | Method | Meaning |
|---|---|---|
| Local socket (a file under `/var/run/postgresql`) | `peer` | Your Ubuntu user name must equal the role name. No password |
| Network, even `127.0.0.1` | `scram-sha-256` | Password, proven without sending it, and stored only as a verifier |

The backend uses the second, the backup the first.

### The setup script

`backend/scripts/setup_db.sql`

```sql
-- One-time setup, run as the postgres superuser:
--   sudo -u postgres psql -f - < scripts/setup_db.sql
-- The users have no password yet, so set one for each afterwards (see README).
\set ON_ERROR_STOP on

CREATE ROLE todo_owner LOGIN;
CREATE ROLE todo_app LOGIN;

ALTER ROLE todo_app SET statement_timeout = '5s';
ALTER ROLE todo_app SET lock_timeout = '2s';
ALTER ROLE todo_app SET idle_in_transaction_session_timeout = '10s';

CREATE DATABASE todo OWNER todo_owner;
CREATE DATABASE todo_test OWNER todo_owner;

REVOKE ALL ON DATABASE todo, todo_test FROM PUBLIC;
GRANT CONNECT ON DATABASE todo, todo_test TO todo_app;

\connect todo
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO todo_app;

\connect todo_test
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO todo_app;
```

| Statement | Meaning |
|---|---|
| `\set ON_ERROR_STOP on` | Stop at the first error |
| `CREATE ROLE x LOGIN` | A user that may connect |
| `ALTER ROLE todo_app SET statement_timeout = '5s'` | A query running longer is cancelled |
| `lock_timeout` | Give up waiting for a locked row |
| `idle_in_transaction_session_timeout` | Close a forgotten open transaction |
| `CREATE DATABASE ... OWNER todo_owner` | Real data, and separate test data |
| `REVOKE ALL ... FROM PUBLIC` | `PUBLIC` means "everyone"; take the defaults away |
| `GRANT ...` | Give back only what is needed |
| `\connect todo` | Switch database, as schema rights are per database |

Timeouts stop one bad request from holding everything up.

## 4. Your three tables

```text
users (one) ----< sessions (many)     deleted together with the user
users (one) ----< todos (many)
```

"One to many": one user has many todos; each todo belongs to one user.

### users

| Column | Rule | Why |
|---|---|---|
| `id` | primary key, random | Identity that never changes |
| `username` | unique, `^[a-z0-9_]{3,30}$` | No duplicates or odd characters |
| `password_hash` | must start `$argon2id$` | A plain password can never be stored by mistake |
| `created_at` | filled by the database | History |

### sessions

| Column | Rule | Why |
|---|---|---|
| `token_hash` | primary key, exactly 32 bytes | SHA-256 of the cookie value |
| `user_id` | foreign key, `ON DELETE CASCADE` | Whose login it is |
| `expires_at` | after `created_at` | Logins end |
| `created_at` | filled by the database | History |

### todos

| Column | Rule | Why |
|---|---|---|
| `id` | primary key, made by the browser | Retries cannot duplicate |
| `user_id` | foreign key | The owner |
| `description` | not blank, at most 500 | Sensible content |
| `due_at` | years 1900 to 2999 | Extreme dates would break reading |
| `is_done` | default false | Done or not |
| `created_at`, `updated_at` | filled automatically | History and ordering |
| `deleted_at` | `NULL` unless deleted | Soft delete |

### The pattern `^[a-z0-9_]{3,30}$`

This is a **regular expression**: `^` start, `[a-z0-9_]` one lowercase letter, digit or underscore, `{3,30}` repeated 3 to 30 times, `$` end.

### The index

```sql
CREATE INDEX ix_todos_user_id_created_at ON todos (user_id, created_at, id)
WHERE deleted_at IS NULL;
```

The app always asks for "this user's live todos in the order added", which this answers directly. Without it, PostgreSQL would read every row of every user. It is a **partial index**: deleted rows are left out. Indexes make reads faster and writes slightly slower.

## 5. SQLAlchemy, the ORM

An **ORM** (object relational mapper) lets you work with Python objects instead of writing SQL text.

| Database | Python |
|---|---|
| Table | Class |
| Column | Attribute |
| Row | Object |

`backend/app/models/todo.py`

```python
class Todo(Base):
    __tablename__ = "todos"
    __table_args__ = (
        # Not empty and not only whitespace.
        CheckConstraint("description ~ '[^[:space:]]'", name="description_not_blank"),
        CheckConstraint(
            f"char_length(description) <= {DESCRIPTION_MAX_LENGTH}", name="description_length"
        ),
        CheckConstraint("isfinite(due_at)", name="due_at_finite"),
        CheckConstraint(
            "due_at >= '1900-01-01 00:00:00+00' AND due_at < '3000-01-01 00:00:00+00'",
            name="due_at_range",
        ),
        Index(
            "ix_todos_user_id_created_at",
            "user_id",
            "created_at",
            "id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    # Generated by the client, so a retried request does not create a duplicate.
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    description: Mapped[str] = mapped_column(Text)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_done: Mapped[bool] = mapped_column(server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
```

- `Mapped[str]` says the attribute holds text; `mapped_column(...)` describes the column.
- `server_default` is filled in by the database; `onupdate` by SQLAlchemy when a row is changed.
- `datetime | None` allows `NULL`.

A query in Python, and the SQL it becomes:

```python
select(Todo).where(Todo.id == todo_id, Todo.user_id == user_id)
```

```sql
SELECT ... FROM todos WHERE todos.id = $1 AND todos.user_id = $2
```

`$1` and `$2` are **parameters**: values travel separately from the command. This is what prevents SQL injection (section 18).

### Connections and the pool

Opening a database connection is slow, so a **pool** keeps a few open and lends them out.

`backend/app/db/session.py`

```python
def build_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_pre_ping=True,
        hide_parameters=True,  # keeps user data out of error messages
        connect_args={"connect_timeout": settings.db_connect_timeout_seconds},
    )
```

| Option | Meaning |
|---|---|
| `pool_size`, `max_overflow` | Normal and extra connections |
| `pool_timeout` | How long to wait for a free one |
| `pool_pre_ping` | Test a connection before use, so a restarted database does not cause errors |
| `hide_parameters` | Keep user data out of error messages |
| `connect_timeout` | Do not hang if the database is away |

A SQLAlchemy **Session** is one unit of work using one transaction. (It is unrelated to a user's login session.)

`app/db/base.py` gives constraints predictable names, such as `ck_todos_description_length`, so later migrations can refer to them.

## 6. Alembic migrations

Your code changes over time, and so must the tables, **without losing the data in them**. A **migration** is a small script describing one change. Alembic runs them in order and records the last one in the table `alembic_version`.

```text
(empty) --0001--> users, sessions, todos --0002--> + limit on due_at
```

`backend/migrations/versions/0002_due_at_range.py`

```python
"""Limit due_at to sensible years.

Dates far outside this range can be stored by PostgreSQL but not read by Python,
so one bad row would break the whole list.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_check_constraint(
        op.f("ck_todos_due_at_range"),
        "todos",
        "due_at >= '1900-01-01 00:00:00+00' AND due_at < '3000-01-01 00:00:00+00'",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_todos_due_at_range"), "todos", type_="check")
```

| Part | Meaning |
|---|---|
| `revision` | This migration's id |
| `down_revision` | The one before it, forming a chain |
| `upgrade()` | Apply the change |
| `downgrade()` | Undo it |

Migration `0001` creates the three tables and ends by giving `todo_app` its rights with `GRANT`.

```bash
alembic current        # where is the database now?
alembic history        # the chain
alembic upgrade head   # apply all new ones ("head" is the latest)
alembic downgrade -1   # undo one: may destroy data
alembic check          # do the models and the database agree?
```

**Adding a column, for example:**

1. Change the model.
2. `alembic revision --autogenerate -m "add priority to todos"`
3. **Read the generated file.** Autogenerate does not notice everything, for example changes to check constraints.
4. A new table also needs its `GRANT`.
5. Back up, `alembic upgrade head`, run `pytest`.

Never edit a migration that has already been applied elsewhere; add a new one. Migrations are a separate command and not run when the app starts, so that structure changes are deliberate, and done with a more powerful user that the app never holds.

---

# Part B: the backend

## 7. Python ideas you need

| Idea | Meaning | Looks like |
|---|---|---|
| Module / package | A file / a folder of files | `from app.services import auth` |
| Function | Named reusable steps | `def login(db, username):` |
| Class / object | A blueprint / a thing made from it | `class Todo(Base):` |
| Type hint | Says what type is expected | `username: str`, `-> User \| None` |
| Decorator | Wraps or registers the function below | `@router.get("/me")` |
| Exception | An error that travels up until caught | `raise InvalidCredentials` |
| `try` / `except` | Catch an exception | |
| `with` | Set up, then always clean up | `with engine.connect() as c:` |
| Generator / `yield` | Pause, hand out a value, resume later | used by `get_db` |
| `async` / `await` | Wait without blocking others | used in the middleware |

## 8. Settings and startup

`backend/app/core/config.py`

```python
class Settings(BaseSettings):
    """Settings of the running backend. All are required: see .env.example."""

    model_config = _CONFIG

    database_url: SecretStr
    app_env: Literal["development", "production"]
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    allowed_origins: str = Field(min_length=1)
    cookie_secure: bool
    session_ttl_days: int = Field(ge=1, le=90)
    auth_rate_limit_attempts: int = Field(ge=1)
    auth_rate_limit_window_seconds: int = Field(ge=1)
    max_body_bytes: int = Field(ge=1024)
    db_pool_size: int = Field(ge=1)
    db_max_overflow: int = Field(ge=0)
    db_pool_timeout_seconds: int = Field(ge=1)
    db_connect_timeout_seconds: int = Field(ge=1)

    @property
    def origins(self) -> frozenset[str]:
        return frozenset(o.strip() for o in self.allowed_origins.split(",") if o.strip())
```

`pydantic-settings` reads each name from the environment or `.env`, converts it to the declared type and checks the limits. **All are required.** If one is wrong the app stops at once, which is better than failing later. `SecretStr` prints as `**********`, and `hide_input_in_errors` keeps values out of error messages.

| Setting | Meaning |
|---|---|
| `DATABASE_URL` | `postgresql+psycopg://USER:PASSWORD@HOST:PORT/DATABASE` |
| `MIGRATION_DATABASE_URL` | The same, as `todo_owner` |
| `TEST_DATABASE_URL`, `TEST_MIGRATION_DATABASE_URL` | The test database |
| `APP_ENV` | `development` enables `/docs` |
| `HOST`, `PORT` | Where to listen |
| `LOG_LEVEL` | How much to log |
| `ALLOWED_ORIGINS` | Pages that may change data |
| `COOKIE_SECURE` | Send the cookie over HTTPS only |
| `SESSION_TTL_DAYS` | Length of a login |
| `AUTH_RATE_LIMIT_ATTEMPTS`, `..._WINDOW_SECONDS` | Attempt limit |
| `MAX_BODY_BYTES` | Largest request |
| `DB_*` | Pool settings |

`backend/main.py`

```python
"""Start the backend with:  python main.py"""

import uvicorn

from app.application import create_app
from app.core.config import Settings
from app.core.logging import configure_logging


def main() -> None:
    settings = Settings()  # stops here if a setting is missing or invalid
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        log_config=None,  # use our JSON logging
        access_log=False,  # the middleware logs each request
        proxy_headers=False,
        server_header=False,
    )


if __name__ == "__main__":
    main()
```

`if __name__ == "__main__":` means "only when this file is run directly". **Uvicorn** is the server; `access_log=False` because our middleware logs requests itself, and `proxy_headers=False` means headers claiming another client address are not believed.

`backend/app/application.py`

```python
def create_app(settings: Settings) -> FastAPI:
    engine = build_engine(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    development = settings.app_env == "development"
    app = FastAPI(
        title="Todo API",
        lifespan=lifespan,
        docs_url="/docs" if development else None,
        redoc_url=None,
        openapi_url="/openapi.json" if development else None,
    )
    app.state.settings = settings
    app.state.session_factory = build_session_factory(engine)
    app.state.rate_limiter = RateLimiter(
        settings.auth_rate_limit_attempts, settings.auth_rate_limit_window_seconds
    )
    alembic_config = Config(str(ENV_FILE.parent / "alembic.ini"))
    app.state.schema_head = ScriptDirectory.from_config(alembic_config).get_current_head()

    # The last one added runs first.
    app.add_middleware(
        RequestGuardMiddleware,
        allowed_origins=settings.origins,
        max_body_bytes=settings.max_body_bytes,
    )
    app.add_middleware(RequestContextMiddleware)
    register_error_handlers(app)

    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(todos.router, prefix=API_PREFIX)
    app.include_router(health.router, prefix=API_PREFIX)
    return app
```

This builds everything once: the connection pool, the rate limiter, the middleware, the error handlers and the routes. A function that builds the app (a **factory**) lets tests build one with different settings.

## 9. The layers

```text
api/  (HTTP)  ->  services/  (rules)  ->  repositories/  (queries)  ->  database
        uses schemas/                          uses models/
```

| Layer | Knows about | Does not know about |
|---|---|---|
| `api` | URLs, status codes, cookies | SQL |
| `services` | Rules and decisions | HTTP |
| `repositories` | Queries | HTTP and rules |

**Models** and **schemas** differ on purpose. A model is a table; a schema is what enters or leaves the API. `User` has a `password_hash`, but `UserResponse` has only `id` and `username`, so the hash cannot be sent out by accident.

`backend/app/schemas/auth.py`

```python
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
```

**Pydantic** checks incoming JSON against these classes. `extra="forbid"` rejects unknown fields, so nobody can slip in something like `"is_admin": true`.

## 10. What happens to every request

```text
RequestContextMiddleware   give an id, time it, add safe headers, catch crashes
  RequestGuardMiddleware   POST/PATCH/DELETE: origin, size, JSON
    routing                find the function for this method and path
      dependencies         rate limit, database session, current user
        validation         Pydantic
          your route function
```

`backend/app/core/middleware.py`

```python
class RequestGuardMiddleware:
    """For requests that change data: check the origin, body size and content type."""

    def __init__(self, app: ASGIApp, allowed_origins: frozenset[str], max_body_bytes: int) -> None:
        self.app = app
        self.allowed_origins = allowed_origins
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in UNSAFE_METHODS:
            await self.app(scope, receive, send)
            return

        async def reject(status: int, detail: str) -> None:
            await problem(status, detail, scope.get("request_id"))(scope, receive, send)

        headers = Headers(scope=scope)
        if headers.get("origin") not in self.allowed_origins:
            await reject(403, "Requests from this origin are not allowed.")
            return

        body = bytearray()
        more = True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > self.max_body_bytes:
                await reject(413, "The request body is too large.")
                return
            more = message.get("more_body", False)

        content_type = headers.get("content-type", "").split(";")[0].strip().lower()
        if body and content_type != "application/json":
            await reject(415, "The request body must be JSON.")
            return

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
```

Headers added to every response: `X-Request-ID` (to find it in logs), `X-Content-Type-Options: nosniff` (the browser must not guess the file type), `Cache-Control: no-store` (private data is not kept in caches).

### Dependencies and one transaction per request

A route says what it needs, and FastAPI supplies it.

`backend/app/api/deps.py`

```python
def get_db(request: Request) -> Iterator[Session]:
    # One transaction per request: commit on success, roll back on any error.
    with request.app.state.session_factory.begin() as session:
        yield session
```

```python
Database = Annotated[Session, Depends(get_db, scope="function")]
```

`session_factory.begin()` opens a transaction. If the route finishes, it is committed; if anything raises, it is rolled back. `scope="function"` makes the commit happen **before** the response is sent, so a success message never refers to data that then fails to save.

---

# Part C: login and security

## 11. Three questions

| Step | Question | Here |
|---|---|---|
| Identification | Who do you say you are? | The username |
| **Authentication** | Can you prove it? | The password at login, then the cookie |
| **Authorization** | What may you do? | Only your own todos |

`401` means "I don't know who you are". `403` means "not allowed". This app answers `404` for another user's todo, so it does not even confirm that it exists.

The username is public-ish identity: 3 to 30 of `a-z 0-9 _`, stored in lowercase, so `Asha` and `asha` are one account. The password is the secret: 12 to 128 characters. Length matters more than symbols; four random words are strong and memorable.

## 12. Storing passwords

### Why not just save the password?

Anyone who read the database (an attacker, a lost backup, a curious administrator) would have every password, and people reuse passwords on other sites.

### Encoding, encryption, hashing

| | Can it be reversed? | Use |
|---|---|---|
| **Encoding** (e.g. Base64) | Yes, by anyone | Representing data. **Not security** |
| **Encryption** | Yes, with the key | Data you must read back |
| **Hashing** | No | Checking that two things match |

The server never needs to *read* your password, only to *check* it. So it hashes.

### What a hash is

A function that turns any input into a fixed-size fingerprint:

- the same input gives the same output
- a tiny change gives a completely different output
- there is no way to compute the input from the output

```bash
echo -n "hello" | sha256sum
echo -n "hellp" | sha256sum      # entirely different
```

Why can it not be reversed? Information is thrown away and mixed thoroughly; infinitely many inputs share a finite set of outputs. The only approach is to **guess an input, hash it and compare**.

### Salt

If two people choose the same password, plain hashes would be identical, and attackers could use huge precomputed lists (**rainbow tables**). A **salt** is random data, different for each user, mixed in before hashing. Same password, different hash:

```text
$argon2id$v=19$m=65536,t=3,p=4$DJJktM3btVvgX6srwKLHhw$CIQHqM4qmIfhAJn8fS0R5mE8koc7C/dF9W93EVVQwZU
$argon2id$v=19$m=65536,t=3,p=4$m5wQzmzRnoi9+TxIKliBEg$VrI1ue6nVR0I946/7HPnCHbYtfTaD84dqAqbayrx+U0
```

Both are hashes of `correct-horse-battery`. The salt is not secret; it is stored with the hash.

### Why Argon2id and not SHA-256

SHA-256 is designed to be **fast**: special hardware tries billions of guesses per second. A password hash should be **deliberately slow and memory hungry**. **Argon2id** won the Password Hashing Competition and is a current standard recommendation.

### Reading a stored hash

From a real registration in this app:

```text
$argon2id$v=19$m=65536,t=3,p=4$aIPvw/wqjS4TX9xmI6MDsQ$MclhhYPlhm52SBO/iqNbsTccw8Ny7JdRVnnFso1DYUE
```

| Piece | Meaning |
|---|---|
| `argon2id` | The algorithm |
| `v=19` | Its version |
| `m=65536` | Uses 65536 KiB (64 MiB) of memory per guess |
| `t=3` | Three passes over that memory |
| `p=4` | Four lanes in parallel |
| `aIPv...` | The salt (16 bytes, written in Base64) |
| `Mclh...` | The hash (32 bytes) |

One check took about a tenth of a second on the test machine. You will not notice; someone making billions of guesses will. The memory requirement makes cheap parallel hardware much less useful.

### Checking a password

The server reads the salt and settings from the stored string, hashes what you typed in the same way and compares. It never "decrypts" anything.

`backend/app/core/security.py`

```python
"""Password hashing and session tokens."""

import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

_hasher = PasswordHasher()  # Argon2id with the library's recommended costs
# Checked when a username does not exist, so both failures take the same time.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except VerificationError:
        return False
    return password_hash is not None


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> bytes:
    # The token is long and random, so a fast hash is enough here.
    return hashlib.sha256(token.encode()).digest()
```

## 13. If the database leaks

This needs an honest answer.

**The attacker cannot reverse the hashes, and cannot log in with them.** Sending the hash as the password would just hash the hash, which does not match.

**But they can still guess.** With the hashes and salts they can try likely passwords on their own computer, where the app's rate limit does not apply.

| Password | Fate after a leak |
|---|---|
| `password1234` | Found quickly: it is on every list |
| `Asha@2026` style | At risk (and this app rejects it as too short) |
| Four unrelated random words, or a password manager's | Practically safe |

Argon2id buys time and raises the cost enormously. It cannot save a guessable password. After any leak, people should change their password.

| Stolen item | Can it be used? |
|---|---|
| `password_hash` | Not directly; weak passwords can be guessed |
| `token_hash` | No: the server hashes what you send, so you need the original token |
| Usernames | Readable |
| **Todo descriptions** | **Readable.** They are not encrypted |
| Backup files | Contain all of the above, so their permissions matter |

And if an attacker can **change** the database, not just read it, hashing no longer protects anything: they could replace a hash with their own. That is why database rights are limited.

## 14. Staying logged in: sessions and cookies

HTTP forgets you after every request. Sending the password each time would be dangerous. So login exchanges the password, once, for a temporary pass.

```text
LOGIN
 browser --- username + password -------------------> server
                                    verify with Argon2id
                                    make random token
                                    store SHA-256(token), user, expiry
 browser <-- Set-Cookie: todo_session=<token> ------- server

LATER REQUESTS
 browser --- Cookie: todo_session=<token> ----------> server
                                    SHA-256(token), find unexpired row -> user

LOGOUT
 browser --- POST /auth/logout ---------------------> server
                                    delete the row; tell the browser to drop the cookie
```

### The token

A **token** is a random secret string, here 32 random bytes (43 characters). It contains no information about you; it is only a key to a row in `sessions`. There are so many possible values that guessing one is hopeless.

Why SHA-256 here, when it was too fast for passwords? Speed matters only when the input can be guessed. A 256 bit random token cannot.

### The cookie

A **cookie** is a small value that a server asks the browser to keep and send back automatically.

```text
set-cookie: todo_session=sVeXkr0vqz6O0Szaphgy0eNoaN33d0RmrJdO9v4WhDE; HttpOnly; Max-Age=604800; Path=/api; SameSite=lax
```

| Part | Meaning | Protects against |
|---|---|---|
| `todo_session=...` | Name and value | |
| `HttpOnly` | JavaScript cannot read it | Injected scripts stealing it |
| `Max-Age=604800` | Lasts 604800 seconds, 7 days | Endless logins |
| `Path=/api` | Sent only with `/api` requests | Needless exposure |
| `SameSite=lax` | Not sent with other sites' background requests or form posts | CSRF |
| `Secure` (off locally) | Sent over HTTPS only | Eavesdropping |

`Secure` is off because you use plain HTTP on your own machine. It must be `true` once HTTPS is used.

Cookies belong to a **host**, not a port. A login made at `127.0.0.1:8000/docs` also works at `127.0.0.1:5173`, but not at `localhost`.

### Sessions compared with JWT

You will meet **JWT** (JSON Web Token): a signed token containing the user's details, which the server can check without a database. The catch is that it stays valid until it expires, so real logout is harder. With one server and one database, database sessions are simpler and can be cancelled at once.

## 15. Seeing the cookie in your browser

Log in at `http://127.0.0.1:5173`, then press **F12**.

**Chrome:** the **Application** tab (it may be behind `»`) → **Storage** → **Cookies** → `http://127.0.0.1:5173`.
**Firefox:** the **Storage** tab → **Cookies** → `http://127.0.0.1:5173`.

You will see `todo_session`, its value, path `/api`, the expiry date, HttpOnly ticked and SameSite Lax.

**Watch it being set:** open the **Network** tab, log out and in again, click the `login` request and look at **Response Headers** for `set-cookie`. Click the next `todos` request and find `Cookie` under **Request Headers**.

**See HttpOnly working:** in the **Console** tab type `document.cookie`. The session cookie is not listed.

**Experiment:** delete the cookie in the Storage panel and reload. You are logged out.

> The cookie value is as good as your password for 7 days. Never paste it into a chat, a screenshot or an issue. If you do, log out: that cancels it.

Look at the server's side:

```bash
sudo -u postgres psql -d todo -c "SELECT u.username, encode(s.token_hash,'hex'), s.expires_at FROM sessions s JOIN users u ON u.id = s.user_id"
```

The stored value differs from the cookie, because it is its hash.

## 16. The login code

### The routes

`backend/app/api/auth.py`

```python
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
```

`backend/app/api/auth.py`

```python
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
```

`backend/app/api/auth.py`

```python
@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Database) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        auth.logout(db, token)
    response.delete_cookie(SESSION_COOKIE, **_cookie_options(request))
```

### The rules

`backend/app/services/auth.py`

```python
def register(db: Session, username: str, password: str) -> User:
    user = users.create(db, username, security.hash_password(password))
    if user is None:
        raise UsernameTaken
    return user
```

`backend/app/services/auth.py`

```python
def login(db: Session, username: str, password: str, ttl: timedelta) -> str:
    """Returns a new session token."""
    user = users.get_by_username(db, username)
    if not security.verify_password(password, user.password_hash if user else None):
        raise InvalidCredentials
    sessions.remove_expired(db, user.id)
    token = security.new_session_token()
    sessions.create(db, security.hash_token(token), user.id, datetime.now(UTC) + ttl)
    return token
```

Line by line:

1. Look the user up.
2. Verify the password. If there is no such user, a **dummy hash** is verified anyway, so that answering takes about as long. Otherwise the timing would reveal which usernames exist.
3. Remove this user's expired sessions.
4. Make a token, store its hash with an expiry, and return the token.

### Creating a user safely

`backend/app/repositories/users.py`

```python
def create(db: Session, username: str, password_hash: str) -> User | None:
    """Returns None if the username is taken. Safe when two requests race."""
    statement = (
        insert(User)
        .values(username=username, password_hash=password_hash)
        .on_conflict_do_nothing(index_elements=[User.username])
        .returning(User)
    )
    return db.scalars(statement).one_or_none()
```

"Check whether the name exists, then insert" has a flaw: two requests can both check before either inserts. This is a **race condition**. `ON CONFLICT DO NOTHING` lets the database decide in one step.

### Every later request

`backend/app/api/deps.py`

```python
def current_user(request: Request, db: Database) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user = auth.user_for_token(db, token) if token else None
    if user is None:
        raise HTTPException(401, "You are not logged in.")
    return user
```

`backend/app/repositories/sessions.py`

```python
def get_user(db: Session, token_hash: bytes) -> User | None:
    statement = (
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == token_hash, UserSession.expires_at > func.now())
    )
    return db.scalars(statement).one_or_none()
```

## 17. Authorization: your todos only

Logging in proves who you are. Every todo query then includes your user id:

`backend/app/repositories/todos.py`

```python
def set_done(db: Session, todo_id: uuid.UUID, user_id: uuid.UUID, is_done: bool) -> Todo | None:
    statement = (
        update(Todo)
        .where(Todo.id == todo_id, Todo.user_id == user_id, Todo.deleted_at.is_(None))
        .values(is_done=is_done)
        .returning(Todo)
    )
    return db.scalars(statement, execution_options={"populate_existing": True}).one_or_none()
```

`Todo.user_id == user_id` is the protection. If Bob sends Asha's todo id, no row matches and he gets `404`. The user id comes from the **session**, never from the request body. Forgetting this check is one of the most common serious bugs on the web, called broken access control. A test with two users guards against it.

## 18. Attacks and defences

### Password guessing (brute force)

`backend/app/core/rate_limit.py`

```python
class RateLimiter:
    def __init__(self, attempts: int, window_seconds: int) -> None:
        self.attempts = attempts
        self.window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int | None:
        """Record an attempt. Returns seconds to wait if the limit is reached."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self.window:
                hits.popleft()
            if len(hits) >= self.attempts:
                return int(self.window - (now - hits[0])) + 1
            hits.append(now)
            return None
```

At most 10 attempts per minute, counted separately for login and register, per client address; then `429` with `Retry-After`. Through the Vite proxy everyone appears as `127.0.0.1`, so they share one counter, and it resets on restart. A public server would need something stronger.

### CSRF (cross-site request forgery)

You are logged in, then visit a malicious page that silently sends "delete" to this app. Your browser might attach your cookie. Three defences: `SameSite=Lax`, the server requires an allowed `Origin` header (set by the browser, not changeable by page scripts), and bodies must be JSON.

### XSS (cross-site scripting)

Someone saves `<script>...</script>` as a description, hoping it runs. React displays text as text, never as code. And `HttpOnly` keeps the cookie from scripts.

### SQL injection

If SQL were built by gluing strings:

```python
"SELECT * FROM users WHERE username = '" + name + "'"
```

the name `' OR '1'='1` would change the meaning of the command. SQLAlchemy sends values as parameters, so they are only ever data.

### CORS, and why you did not need it

An **origin** is scheme + host + port. Browsers stop a page from reading another origin's responses unless that server allows it (**CORS**). The page and `/api` share one origin here, thanks to the Vite proxy, so nothing was opened up.

### Username discovery

Login gives one message for both mistakes. **Registration does reveal** that a name is taken (`409`), as most sites do; the rate limit slows anyone collecting names.

### Eavesdropping

Passwords and cookies travel unencrypted over HTTP. Fine inside your laptop, **not acceptable over a network**.

### A real refusal

A login from another origin, captured from this app:

```json
{"type":"about:blank","title":"Forbidden","status":403,"detail":"Requests from this origin are not allowed.","request_id":"571a57d101384938ab389a02d609bb29"}
```

---

# Part D: the rest

## 19. Todo features

`backend/app/services/todos.py`

```python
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
```

**Safe retries.** If the network drops after the server saved your todo, you do not know whether it worked. You press Add again. Because the browser chose the id, the server recognises it: same id and content returns `200` with no duplicate. A used id with anything else returns `409`. An operation safe to repeat is **idempotent**. Mark done sends the wanted value (`true`), not "flip", and delete may be repeated, for the same reason.

**Soft delete.** Deleting sets `deleted_at`. The row remains and can be recovered by an administrator.

**Pagination.** Returning a million rows at once would be slow, so the list comes in pages.

`backend/app/services/todos.py`

```python
def list_page(
    db: Session, user_id: uuid.UUID, limit: int, cursor: str | None
) -> tuple[Sequence[Todo], str | None]:
    after = _decode_cursor(cursor) if cursor else None
    # One extra row tells us whether there is another page.
    rows = todos.list_page(db, user_id, limit + 1, after)
    page = rows[:limit]
    return page, _encode_cursor(page[-1]) if len(rows) > limit else None
```

It asks for one row more than needed, to learn whether another page exists. The **cursor** records where the page ended (the last `created_at` and `id`, Base64 encoded, which is encoding and not secrecy). Unlike "skip 50 rows", it does not miss or repeat rows when data changes.

**Time zones.** You enter India time (UTC+05:30). The browser converts it to an exact moment, and `timestamptz` stores that moment. `10:00+05:30` and `04:30Z` (`Z` means UTC) are the same instant. The API refuses a time without an offset, because it would be ambiguous.

`backend/app/schemas/todo.py`

```python
class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    description: Description
    due_at: DueAt
```

The description is trimmed, must be 1 to 500 characters and free of characters the database cannot store; the date must be sensible.

### All routes

| Method and path (under `/api/v1`) | Login? | Success |
|---|---|---|
| `POST /auth/register` | no | 201 |
| `POST /auth/login` | no | 204 |
| `POST /auth/logout` | no | 204 |
| `GET /auth/me` | yes | 200 |
| `GET /todos?limit&cursor` | yes | 200 |
| `POST /todos` | yes | 201 (200 if repeated) |
| `PATCH /todos/{id}` | yes | 200 |
| `DELETE /todos/{id}` | yes | 204 |
| `GET /health/live` | no | 200 |
| `GET /health/ready` | no | 200 or 503 |

**Health checks** let a machine ask whether the app is well. *Live*: the process answers. *Ready*: it can also reach the database, and the schema version matches the code. Monitoring and Kubernetes use exactly this pair.

## 20. Errors and logging

All errors have one shape (a standard called **RFC 9457**):

```json
{"type":"about:blank","title":"Unauthorized","status":401,"detail":"Wrong username or password.","request_id":"c3eea742720d49a4b81507dd533a9eb2"}
```

Internals are never shown to the client. To investigate, search the log for the `request_id`. Validation errors name the field but do not repeat what you sent, which might be a password. When something crashes, the log records the error's type and location, not its message, which could contain user data.

## 21. Tests

```bash
cd ~/Desktop/todo/backend && source .venv/bin/activate
pytest            # all
pytest -v         # show every test name
pytest tests/test_auth.py -k login
```

Tests use `todo_test`, and refuse to run on a database whose name does not end in `_test`, because they wipe it. A **fixture** is setup that tests ask for by naming it as a parameter. Each test runs inside a transaction that is rolled back, so tests do not affect each other.

`backend/tests/test_auth.py`

```python
def test_login_me_logout(client, db):
    register(client)
    response = login(client)
    assert response.status_code == 204
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api" in cookie

    token = client.cookies[SESSION_COOKIE]
    stored = db.execute(text("SELECT token_hash FROM sessions")).scalar_one()
    assert bytes(stored) == hash_token(token)

    assert client.get("/api/v1/auth/me").json()["username"] == "alice"
    assert client.post("/api/v1/auth/logout").status_code == 204

    # The old token must not work, even if someone kept a copy of it.
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get("/api/v1/auth/me").status_code == 401
```

Read it as a story: register, log in, check the cookie's flags, check that only the hash is stored, use it, log out, and prove the old token no longer works. `assert` means "this must be true".

| File | Proves |
|---|---|
| `test_database.py` | Migrations reverse; bad rows are rejected; `todo_app` cannot drop or delete |
| `test_auth.py` | Accounts, sessions, expiry, rate limit, origin and size checks |
| `test_todos.py` | Actions, retries, paging, users kept apart |

### Updating packages

```bash
uv pip compile --upgrade requirements.in -o requirements.txt
pip install -r requirements.txt && pytest
```

## 22. Try it yourself

With the backend running:

```bash
B=http://127.0.0.1:8000/api/v1
curl -i $B/health/ready

# register and log in; -c saves cookies to a file
curl -i -H 'Origin: http://127.0.0.1:8000' -H 'Content-Type: application/json' \
  -d '{"username":"practice","password":"a-practice-password"}' $B/auth/register
curl -i -c /tmp/jar -H 'Origin: http://127.0.0.1:8000' -H 'Content-Type: application/json' \
  -d '{"username":"practice","password":"a-practice-password"}' $B/auth/login

# -b sends the saved cookie
curl -i -b /tmp/jar $B/auth/me
curl -i -b /tmp/jar "$B/todos?limit=5"
```

Then predict the status code before trying each: leave out the `Origin` header; use a wrong password; call `/todos` without `-b`; send the password `short`.

**Check your understanding**

1. Why is the session token stored as a hash?
2. Why does a password need a slow hash, but a random token does not?
3. Which single condition stops Bob editing Asha's todo?
4. What can a thief do with a stolen backup, and what can they not do?
5. Why does the browser, not the server, create a todo's id?
