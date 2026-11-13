"""运维删除申请结果通知。

Revision ID: 0003
Revises: 0002
Create Date: 2026-11-13 11:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "ops_delete_requests",
        sa.Column("requester_read_at", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_ops_delete_requests_requester_notice",
        "ops_delete_requests",
        ["requester_id", "status", "requester_read_at"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        "ix_ops_delete_requests_requester_notice",
        table_name="ops_delete_requests",
    )
    op.drop_column("ops_delete_requests", "requester_read_at")
