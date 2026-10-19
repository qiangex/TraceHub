"""工时支持独立填报

- `worklogs.item_id` 改为可空，删除记录时保留历史工时
- 新增 `content` 保存工作内容
- 新增 `project_id`，让独立工时仍可参与项目汇总

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-19 13:30:00.000000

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
    op.add_column("worklogs", sa.Column("content", sa.String(length=255), nullable=True))
    op.add_column("worklogs", sa.Column("project_id", sa.Integer(), nullable=True))

    op.execute(
        """
        UPDATE worklogs
        SET content = COALESCE(
            (SELECT items.title FROM items WHERE items.id = worklogs.item_id),
            '未命名工时'
        )
        """
    )
    op.execute(
        """
        UPDATE worklogs
        SET project_id = (SELECT items.project_id FROM items WHERE items.id = worklogs.item_id)
        """
    )
    op.alter_column("worklogs", "content", existing_type=sa.String(length=255), nullable=False)
    op.alter_column("worklogs", "item_id", existing_type=sa.Integer(), nullable=True)

    op.drop_constraint("worklogs_item_id_fkey", "worklogs", type_="foreignkey")
    op.create_foreign_key(
        "worklogs_item_id_fkey",
        "worklogs",
        "items",
        ["item_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_foreign_key(
        "worklogs_project_id_fkey",
        "worklogs",
        "projects",
        ["project_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(op.f("ix_worklogs_project_id"), "worklogs", ["project_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_worklogs_project_id"), table_name="worklogs")
    op.drop_constraint("worklogs_project_id_fkey", "worklogs", type_="foreignkey")

    # 旧结构要求每条工时都必须有记录，独立工时无法保留。
    op.execute("DELETE FROM worklogs WHERE item_id IS NULL")
    op.drop_constraint("worklogs_item_id_fkey", "worklogs", type_="foreignkey")
    op.create_foreign_key(
        "worklogs_item_id_fkey",
        "worklogs",
        "items",
        ["item_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.alter_column("worklogs", "item_id", existing_type=sa.Integer(), nullable=False)
    op.drop_column("worklogs", "project_id")
    op.drop_column("worklogs", "content")
