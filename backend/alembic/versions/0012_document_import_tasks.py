"""Add persistent document import tasks.

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0012"
down_revision: str | Sequence[str] | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_import_tasks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.String(length=40), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=True),
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("document_title", sa.String(length=255), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=24), nullable=False),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("parse_source", sa.String(length=16), nullable=True),
        sa.Column("create_worklogs", sa.Boolean(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("assignee_id", sa.Integer(), nullable=True),
        sa.Column("requested_by", sa.Integer(), nullable=True),
        sa.Column("entry_count", sa.Integer(), nullable=False),
        sa.Column("created_count", sa.Integer(), nullable=False),
        sa.Column("worklog_count", sa.Integer(), nullable=False),
        sa.Column("attachment_count", sa.Integer(), nullable=False),
        sa.Column("warnings", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("draft", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assignee_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["version_id"], ["library_document_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_document_import_tasks_batch_id"),
        "document_import_tasks",
        ["batch_id"],
        unique=False,
    )
    op.create_index(
        "ix_document_import_tasks_batch",
        "document_import_tasks",
        ["batch_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_dept_id"),
        "document_import_tasks",
        ["dept_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_document_id"),
        "document_import_tasks",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_project_id"),
        "document_import_tasks",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_requested_by"),
        "document_import_tasks",
        ["requested_by"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_status"),
        "document_import_tasks",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_document_import_tasks_status_created",
        "document_import_tasks",
        ["status", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_tasks_version_id"),
        "document_import_tasks",
        ["version_id"],
        unique=False,
    )

    op.create_table(
        "document_import_task_items",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.Column("item_code", sa.String(length=32), nullable=False),
        sa.Column("item_title", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["document_import_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "item_id", name="uq_import_task_item"),
    )
    op.create_index(
        op.f("ix_document_import_task_items_item_id"),
        "document_import_task_items",
        ["item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_document_import_task_items_task_id"),
        "document_import_task_items",
        ["task_id"],
        unique=False,
    )

    op.execute(
        """
        INSERT INTO sys_menu (
            parent_id, menu_name, order_num, path, route_name, component,
            query_param, is_cache, menu_type, visible, status, perms, icon,
            active_menu, remark, created_at, updated_at
        )
        SELECT
            parent.id, '导入任务', 5, '/records/imports', 'records_imports',
            'views/records/imports/index.vue', NULL, 'Y', 'C', '0', '0', NULL,
            'mdi:file-import-outline', NULL, '批量导入资料版本，跟踪解析进度和生成记录',
            now(), now()
        FROM sys_menu parent
        WHERE parent.menu_type = 'M'
          AND parent.path = '/records'
          AND NOT EXISTS (
              SELECT 1 FROM sys_menu existing WHERE existing.route_name = 'records_imports'
          )
        """
    )
    op.execute(
        """
        INSERT INTO sys_role_menu (role_id, menu_id)
        SELECT DISTINCT source.role_id, import_menu.id
        FROM sys_role_menu source
        JOIN sys_menu source_menu ON source_menu.id = source.menu_id
        JOIN sys_menu import_menu ON import_menu.route_name = 'records_imports'
        WHERE source_menu.route_name IN ('records_library', 'records_ledger')
          AND NOT EXISTS (
              SELECT 1
              FROM sys_role_menu existing
              WHERE existing.role_id = source.role_id
                AND existing.menu_id = import_menu.id
          )
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM sys_menu WHERE route_name = 'records_imports'")
    op.drop_table("document_import_task_items")
    op.drop_table("document_import_tasks")
