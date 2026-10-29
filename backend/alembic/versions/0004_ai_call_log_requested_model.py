"""记录 AI 调用的请求模型，与上游响应模型分开保存。

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-28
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
    op.add_column("ai_call_log", sa.Column("requested_model", sa.String(length=200), nullable=True))
    op.execute("UPDATE ai_call_log SET requested_model = model WHERE requested_model IS NULL")
    op.alter_column(
        "ai_call_log",
        "requested_model",
        existing_type=sa.String(length=200),
        nullable=False,
        server_default="",
    )
    op.create_index(
        "ix_ai_call_log_requested_model_created",
        "ai_call_log",
        ["requested_model", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_ai_call_log_requested_model_created", table_name="ai_call_log")
    op.drop_column("ai_call_log", "requested_model")
