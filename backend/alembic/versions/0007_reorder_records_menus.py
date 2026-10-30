"""将记录看板调整到台账检索之前。

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-29
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0007"
down_revision: str | Sequence[str] | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET order_num = CASE route_name
            WHEN 'records_board' THEN 3
            WHEN 'records_search' THEN 4
        END
        WHERE route_name IN ('records_board', 'records_search')
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET order_num = CASE route_name
            WHEN 'records_search' THEN 3
            WHEN 'records_board' THEN 4
        END
        WHERE route_name IN ('records_board', 'records_search')
        """
    )
