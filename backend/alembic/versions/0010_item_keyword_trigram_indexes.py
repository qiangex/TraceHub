"""Add trigram indexes for record keyword search.

Revision ID: 0010
Revises: 0009
Create Date: 2026-11-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0010"
down_revision: str | Sequence[str] | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    for column in ("title", "description", "raw_text"):
        op.execute(
            f"CREATE INDEX ix_items_{column}_trgm "
            f"ON items USING gin ({column} gin_trgm_ops)"
        )


def downgrade() -> None:
    for column in ("title", "description", "raw_text"):
        op.drop_index(f"ix_items_{column}_trgm", table_name="items")
