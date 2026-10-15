"""补齐已闭环记录的完成时间

早期演示数据是直接构造 ORM 实例写入的，flush 之前拿不到列默认值，导致
状态已经是"已完成/不做"但 completed_at 为空的记录。这类记录在周报汇总和
"完成时间"筛选里都会漏掉，这里一次性补齐。

Revision ID: c3d5a1e70f24
Revises: b7c1f0a45d92
Create Date: 2026-10-16 05:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c3d5a1e70f24"
down_revision: str | Sequence[str] | None = "b7c1f0a45d92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    # COALESCE 在 SQLite 和 PostgreSQL 上都可用；没有 last_activity_at 时退回 updated_at
    op.execute(
        sa.text(
            "UPDATE items SET completed_at = COALESCE(last_activity_at, updated_at, created_at) "
            "WHERE completed_at IS NULL AND status IN ('done', 'wont_do')"
        )
    )


def downgrade() -> None:
    """Downgrade schema.

    补齐的是缺失值，回退时无法区分哪些是补出来的，因此不做数据回滚。
    """
