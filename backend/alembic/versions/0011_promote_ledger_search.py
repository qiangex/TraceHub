"""Promote ledger search to a first-level menu.

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0011"
down_revision: str | Sequence[str] | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET route_name = 'search',
            parent_id = NULL,
            path = '/search',
            component = 'views/search/index.vue',
            order_num = 2
        WHERE route_name = 'records_search'
        """
    )
    op.execute("UPDATE sys_menu SET order_num = 3 WHERE parent_id IS NULL AND path = '/records'")
    op.execute("UPDATE sys_menu SET order_num = 4 WHERE parent_id IS NULL AND path = '/summary'")
    op.execute("UPDATE sys_menu SET order_num = 5 WHERE parent_id IS NULL AND path = '/repositories'")
    op.execute("UPDATE sys_menu SET order_num = 6 WHERE parent_id IS NULL AND path = '/system'")


def downgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET route_name = 'records_search',
            parent_id = (
                SELECT id
                FROM sys_menu
                WHERE parent_id IS NULL AND path = '/records'
                ORDER BY id
                LIMIT 1
            ),
            path = '/records/search',
            component = 'views/records/search/index.vue',
            order_num = 4
        WHERE route_name = 'search'
        """
    )
    op.execute("UPDATE sys_menu SET order_num = 2 WHERE parent_id IS NULL AND path = '/records'")
    op.execute("UPDATE sys_menu SET order_num = 3 WHERE parent_id IS NULL AND path = '/summary'")
    op.execute("UPDATE sys_menu SET order_num = 4 WHERE parent_id IS NULL AND path = '/repositories'")
    op.execute("UPDATE sys_menu SET order_num = 5 WHERE parent_id IS NULL AND path = '/system'")
