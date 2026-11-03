"""将工时统计调整到周报汇总之前。

Revision ID: 0013
Revises: 0012
Create Date: 2026-11-03
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0013"
down_revision: str | Sequence[str] | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET order_num = CASE route_name
            WHEN 'summary_worklogs' THEN 1
            WHEN 'summary_reports' THEN 2
        END
        WHERE route_name IN ('summary_worklogs', 'summary_reports')
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET order_num = CASE route_name
            WHEN 'summary_reports' THEN 1
            WHEN 'summary_worklogs' THEN 2
        END
        WHERE route_name IN ('summary_worklogs', 'summary_reports')
        """
    )
