"""Add password revocation and dorm-specific ticket fields.

Revision ID: 20260728_0002
Revises: 20260728_0001
Create Date: 2026-07-28
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20260728_0002"
down_revision: str | None = "20260728_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column(
                "auth_version",
                sa.Integer(),
                nullable=False,
                server_default=sa.text("1"),
            )
        )

    with op.batch_alter_table("tickets") as batch_op:
        batch_op.add_column(
            sa.Column(
                "category",
                sa.Enum(
                    "PLUMBING",
                    "ELECTRICAL",
                    "INTERNET",
                    "CLEANING",
                    "FURNITURE",
                    "ACCESS",
                    "OTHER",
                    name="ticketcategory",
                    native_enum=False,
                    length=20,
                ),
                nullable=False,
                server_default="OTHER",
            )
        )
        batch_op.add_column(sa.Column("location", sa.String(length=150), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tickets") as batch_op:
        batch_op.drop_column("location")
        batch_op.drop_column("category")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("auth_version")
