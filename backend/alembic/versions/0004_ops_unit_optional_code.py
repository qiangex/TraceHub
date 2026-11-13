"""运维单位编码改为选填。

Revision ID: 0004
Revises: 0003
Create Date: 2026-11-13 15:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column(
        "ops_units",
        "code",
        existing_type=sa.String(length=64),
        nullable=True,
    )
    op.alter_column(
        "ops_purge_records",
        "unit_code_snapshot",
        existing_type=sa.String(length=64),
        nullable=True,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "UPDATE ops_units "
        "SET code = 'UNIT-' || id || '-' || substr(md5(random()::text), 1, 8) "
        "WHERE code IS NULL"
    )
    op.execute("UPDATE ops_purge_records SET unit_code_snapshot = '-' WHERE unit_code_snapshot IS NULL")
    op.alter_column(
        "ops_purge_records",
        "unit_code_snapshot",
        existing_type=sa.String(length=64),
        nullable=False,
    )
    op.alter_column(
        "ops_units",
        "code",
        existing_type=sa.String(length=64),
        nullable=False,
    )
