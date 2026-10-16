"""工时表与记录估点

两步功能的地基：
- 新建 `worklogs` 表存报工明细（人天，一条记录可多次报工）
- `items` 加 `estimated_days` 存估点，用来和实际报工对账

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-16 13:40:32.316572

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "worklogs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_worklogs_item_id"), "worklogs", ["item_id"], unique=False)
    op.create_index("ix_worklogs_user_date", "worklogs", ["user_id", "work_date"], unique=False)
    op.create_index(op.f("ix_worklogs_user_id"), "worklogs", ["user_id"], unique=False)
    op.create_index("ix_worklogs_work_date", "worklogs", ["work_date"], unique=False)
    op.add_column("items", sa.Column("estimated_days", sa.Numeric(precision=6, scale=2), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("items", "estimated_days")
    op.drop_index("ix_worklogs_work_date", table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_user_id"), table_name="worklogs")
    op.drop_index("ix_worklogs_user_date", table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_item_id"), table_name="worklogs")
    op.drop_table("worklogs")
