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
