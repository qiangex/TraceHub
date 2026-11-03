"""Add a short title to worklogs.

Revision ID: 0014
Revises: 0013
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014"
down_revision: str | Sequence[str] | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("worklogs", sa.Column("title", sa.String(length=255), nullable=True))
    op.execute("UPDATE worklogs SET title = content WHERE title IS NULL OR title = ''")
    op.alter_column("worklogs", "title", nullable=False)


def downgrade() -> None:
    op.drop_column("worklogs", "title")
