"""Create users, sessions and todos, and grant the app its rights.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def timestamp(name: str, nullable: bool = False, default: bool = True) -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=nullable,
        server_default=sa.func.now() if default else None,
    )


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("username", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        timestamp("created_at"),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("username", name="uq_users_username"),
        sa.CheckConstraint("username ~ '^[a-z0-9_]{3,30}$'", name=op.f("ck_users_username_format")),
        sa.CheckConstraint(
            "starts_with(password_hash, '$argon2id$')", name=op.f("ck_users_password_hashed")
        ),
    )
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.LargeBinary(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        timestamp("expires_at", default=False),
        timestamp("created_at"),
        sa.PrimaryKeyConstraint("token_hash", name="pk_sessions"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_sessions_user_id", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "octet_length(token_hash) = 32", name=op.f("ck_sessions_token_hash_length")
        ),
        sa.CheckConstraint(
            "expires_at > created_at", name=op.f("ck_sessions_expires_after_created")
        ),
    )
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "todos",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        timestamp("due_at", default=False),
        sa.Column("is_done", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        timestamp("created_at"),
        timestamp("updated_at"),
        timestamp("deleted_at", nullable=True, default=False),
        sa.PrimaryKeyConstraint("id", name="pk_todos"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_todos_user_id"),
        sa.CheckConstraint(
            "description ~ '[^[:space:]]'", name=op.f("ck_todos_description_not_blank")
        ),
        sa.CheckConstraint(
            "char_length(description) <= 500", name=op.f("ck_todos_description_length")
        ),
        sa.CheckConstraint("isfinite(due_at)", name=op.f("ck_todos_due_at_finite")),
    )
    op.create_index(
        "ix_todos_user_id_created_at",
        "todos",
        ["user_id", "created_at", "id"],
        postgresql_where=sa.text("deleted_at IS NULL"),
    )

    # Least privilege: the running app gets only what it needs.
    op.execute("GRANT SELECT, INSERT ON users TO todo_app")
    op.execute("GRANT SELECT, INSERT, DELETE ON sessions TO todo_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON todos TO todo_app")
    op.execute("GRANT SELECT ON alembic_version TO todo_app")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON alembic_version FROM todo_app")
    op.drop_table("todos")
    op.drop_table("sessions")
    op.drop_table("users")
