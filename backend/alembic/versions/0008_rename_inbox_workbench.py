"""Rename the inbox menu to today's actions.

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-30
"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0008"
down_revision: str | Sequence[str] | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET menu_name = '今日行动',
            icon = 'mdi:timeline-clock-outline'
        WHERE route_name = 'inbox'
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET menu_name = '待办中心',
            icon = 'mdi:clipboard-text-clock-outline'
        WHERE route_name = 'inbox'
        """
    )
