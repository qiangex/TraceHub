"""把"决策记录"并入"待跟进"

记录类型收敛为 需求 / 整改问题 / 待跟进 三种，原有 decision 数据统一改写为 followup，
避免历史记录变成未知类型在前端显示成空白。

Revision ID: b7c1f0a45d92
Revises: e2bdbd86973c
Create Date: 2026-10-15 23:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "b7c1f0a45d92"
down_revision: str | Sequence[str] | None = "e2bdbd86973c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(sa.text("UPDATE items SET type = 'followup' WHERE type = 'decision'"))


def downgrade() -> None:
    """Downgrade schema.

    decision 已无法与 followup 区分，降级时不回滚数据，只保证结构可回退。
    """
