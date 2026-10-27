"""repository async sync

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-27 15:30:00.000000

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
    """保存 SVN 密码密文，并记录异步拉取任务进度。"""
    op.add_column("code_repositories", sa.Column("svn_password_encrypted", sa.Text(), nullable=True))
    op.add_column(
        "code_repositories",
        sa.Column("sync_status", sa.String(length=16), server_default="idle", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_target_revision", sa.BigInteger(), server_default="0", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_total_revisions", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_processed_revisions", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_imported", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_duplicates", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "code_repositories",
        sa.Column("sync_linked_items", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("code_repositories", sa.Column("sync_started_at", sa.DateTime(), nullable=True))
    op.add_column("code_repositories", sa.Column("sync_finished_at", sa.DateTime(), nullable=True))
    op.add_column("code_repositories", sa.Column("sync_message", sa.Text(), nullable=True))


def downgrade() -> None:
    """移除异步拉取进度和密码密文。"""
    op.drop_column("code_repositories", "sync_message")
    op.drop_column("code_repositories", "sync_finished_at")
    op.drop_column("code_repositories", "sync_started_at")
    op.drop_column("code_repositories", "sync_linked_items")
    op.drop_column("code_repositories", "sync_duplicates")
    op.drop_column("code_repositories", "sync_imported")
    op.drop_column("code_repositories", "sync_processed_revisions")
    op.drop_column("code_repositories", "sync_total_revisions")
    op.drop_column("code_repositories", "sync_target_revision")
    op.drop_column("code_repositories", "sync_status")
    op.drop_column("code_repositories", "svn_password_encrypted")
