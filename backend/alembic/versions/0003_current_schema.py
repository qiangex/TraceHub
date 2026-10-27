"""TraceHub 当前结构基线迁移。

包含当前全部业务表、系统管理表、代码仓库、AI 模型配置、调用审计，
以及部门、角色、用户、菜单和 RBAC 初始化数据。
新库从空库一次创建到当前完整结构；后续结构变更从 0004 开始追加。

Revision ID: 0003
Revises:
Create Date: 2026-10-26 11:14:33.138550

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """创建当前完整表结构和初始化数据。"""
    op.create_table(
        "ai_provider",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("provider_type", sa.String(length=16), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=False),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("current_model", sa.String(length=200), nullable=True),
        sa.Column("available_models", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=True),
        sa.Column("timeout_seconds", sa.Float(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_test_at", sa.DateTime(), nullable=True),
        sa.Column("last_test_ok", sa.Boolean(), nullable=True),
        sa.Column("last_test_latency_ms", sa.Integer(), nullable=True),
        sa.Column("last_test_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_provider_is_active"), "ai_provider", ["is_active"], unique=False)
    op.create_index(op.f("ix_ai_provider_name"), "ai_provider", ["name"], unique=True)
    op.create_index(op.f("ix_ai_provider_role"), "ai_provider", ["role"], unique=False)
    op.create_index(
        "uq_ai_provider_role_default",
        "ai_provider",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'default'"),
    )
    op.create_index(
        "uq_ai_provider_role_fallback",
        "ai_provider",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'fallback'"),
    )
    op.create_table(
        "sys_dept",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("ancestors", sa.String(length=500), nullable=False),
        sa.Column("dept_name", sa.String(length=64), nullable=False),
        sa.Column("order_num", sa.Integer(), nullable=False),
        sa.Column("leader_id", sa.Integer(), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("status", sa.String(length=1), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["parent_id"], ["sys_dept.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_dept_parent_id"), "sys_dept", ["parent_id"], unique=False)
    op.create_index(op.f("ix_sys_dept_status"), "sys_dept", ["status"], unique=False)
    op.create_table(
        "sys_menu",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("menu_name", sa.String(length=64), nullable=False),
        sa.Column("order_num", sa.Integer(), nullable=False),
        sa.Column("path", sa.String(length=200), nullable=True),
        sa.Column("route_name", sa.String(length=100), nullable=True),
        sa.Column("component", sa.String(length=255), nullable=True),
        sa.Column("query_param", sa.String(length=255), nullable=True),
        sa.Column("is_cache", sa.String(length=1), nullable=False),
        sa.Column("menu_type", sa.String(length=1), nullable=False),
        sa.Column("visible", sa.String(length=1), nullable=False),
        sa.Column("status", sa.String(length=1), nullable=False),
        sa.Column("perms", sa.String(length=100), nullable=True),
        sa.Column("icon", sa.String(length=100), nullable=True),
        sa.Column("active_menu", sa.String(length=255), nullable=True),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["parent_id"], ["sys_menu.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_menu_menu_type"), "sys_menu", ["menu_type"], unique=False)
    op.create_index(op.f("ix_sys_menu_parent_id"), "sys_menu", ["parent_id"], unique=False)
    op.create_index(op.f("ix_sys_menu_perms"), "sys_menu", ["perms"], unique=False)
    op.create_index(op.f("ix_sys_menu_route_name"), "sys_menu", ["route_name"], unique=True)
    op.create_index(op.f("ix_sys_menu_status"), "sys_menu", ["status"], unique=False)
    op.create_table(
        "sys_role",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("role_name", sa.String(length=64), nullable=False),
        sa.Column("role_key", sa.String(length=64), nullable=False),
        sa.Column("role_sort", sa.Integer(), nullable=False),
        sa.Column("data_scope", sa.String(length=1), nullable=False),
        sa.Column("menu_check_strictly", sa.Boolean(), nullable=False),
        sa.Column("dept_check_strictly", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=1), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_role_role_key"), "sys_role", ["role_key"], unique=True)
    op.create_index(op.f("ix_sys_role_status"), "sys_role", ["status"], unique=False)
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("color", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_tags_name"), "tags", ["name"], unique=True)
    op.create_table(
        "sys_role_dept",
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["sys_role.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "dept_id"),
    )
    op.create_table(
        "sys_role_menu",
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column("menu_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["menu_id"], ["sys_menu.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["role_id"], ["sys_role.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("role_id", "menu_id"),
    )
    op.create_table(
        "sys_user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("display_name", sa.String(length=64), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("dept_id", sa.Integer(), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("job_title", sa.String(length=64), nullable=True),
        sa.Column("avatar_url", sa.String(length=512), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("login_date", sa.DateTime(), nullable=True),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )
    op.create_index(op.f("ix_sys_user_dept_id"), "sys_user", ["dept_id"], unique=False)
    op.create_index(op.f("ix_sys_user_username"), "sys_user", ["username"], unique=True)
    op.create_table(
        "ai_call_log",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("request_id", sa.String(length=40), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("usage_scene", sa.String(length=64), nullable=False),
        sa.Column("provider_id", sa.Integer(), nullable=True),
        sa.Column("provider_name", sa.String(length=128), nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("call_type", sa.String(length=24), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("fallback_used", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.String(length=32), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["provider_id"], ["ai_provider.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_call_log_call_type"), "ai_call_log", ["call_type"], unique=False)
    op.create_index("ix_ai_call_log_created_at", "ai_call_log", ["created_at"], unique=False)
    op.create_index("ix_ai_call_log_model_created", "ai_call_log", ["model", "created_at"], unique=False)
    op.create_index("ix_ai_call_log_provider_created", "ai_call_log", ["provider_id", "created_at"], unique=False)
    op.create_index("ix_ai_call_log_request_attempt", "ai_call_log", ["request_id", "attempt"], unique=False)
    op.create_index("ix_ai_call_log_success_created", "ai_call_log", ["success", "created_at"], unique=False)
    op.create_index(op.f("ix_ai_call_log_usage_scene"), "ai_call_log", ["usage_scene"], unique=False)
    op.create_index(op.f("ix_ai_call_log_user_id"), "ai_call_log", ["user_id"], unique=False)
    op.create_table(
        "projects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["owner_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_projects_dept_id"), "projects", ["dept_id"], unique=False)
    op.create_index(op.f("ix_projects_name"), "projects", ["name"], unique=True)
    op.create_table(
        "sys_user_role",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["sys_role.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )
    op.create_table(
        "code_repositories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("provider", sa.String(length=16), nullable=False),
        sa.Column("svn_url", sa.String(length=512), nullable=True),
        sa.Column("svn_username", sa.String(length=128), nullable=True),
        sa.Column("svn_password_encrypted", sa.Text(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("include_paths", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("exclude_paths", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("last_synced_revision", sa.BigInteger(), nullable=False),
        sa.Column("last_synced_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("sync_status", sa.String(length=16), server_default="idle", nullable=False),
        sa.Column("sync_target_revision", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("sync_total_revisions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sync_processed_revisions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sync_imported", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sync_duplicates", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sync_linked_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sync_started_at", sa.DateTime(), nullable=True),
        sa.Column("sync_finished_at", sa.DateTime(), nullable=True),
        sa.Column("sync_message", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_code_repositories_is_active"), "code_repositories", ["is_active"], unique=False)
    op.create_index(op.f("ix_code_repositories_name"), "code_repositories", ["name"], unique=True)
    op.create_index(op.f("ix_code_repositories_project_id"), "code_repositories", ["project_id"], unique=False)
    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(length=255), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column("reporter_id", sa.Integer(), nullable=True),
        sa.Column("assignee_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=8), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("estimated_days", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("external_ref", sa.String(length=128), nullable=True),
        sa.Column("ai_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assignee_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reporter_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_items_assignee_id"), "items", ["assignee_id"], unique=False)
    op.create_index("ix_items_assignee_status", "items", ["assignee_id", "status"], unique=False)
    op.create_index(op.f("ix_items_deleted_at"), "items", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_items_dept_id"), "items", ["dept_id"], unique=False)
    op.create_index("ix_items_due_date", "items", ["due_date"], unique=False)
    op.create_index(op.f("ix_items_external_ref"), "items", ["external_ref"], unique=False)
    op.create_index("ix_items_last_activity", "items", ["last_activity_at"], unique=False)
    op.create_index(op.f("ix_items_priority"), "items", ["priority"], unique=False)
    op.create_index(op.f("ix_items_project_id"), "items", ["project_id"], unique=False)
    op.create_index("ix_items_project_status", "items", ["project_id", "status"], unique=False)
    op.create_index(op.f("ix_items_status"), "items", ["status"], unique=False)
    op.create_index(op.f("ix_items_type"), "items", ["type"], unique=False)
    op.create_table(
        "attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_attachments_item_id"), "attachments", ["item_id"], unique=False)
    op.create_table(
        "code_commits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("repository_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.BigInteger(), nullable=False),
        sa.Column("author_name", sa.String(length=128), nullable=False),
        sa.Column("committed_at", sa.DateTime(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("changed_files", sa.Integer(), nullable=False),
        sa.Column("added_lines", sa.Integer(), nullable=False),
        sa.Column("deleted_lines", sa.Integer(), nullable=False),
        sa.Column("binary_files", sa.Integer(), nullable=False),
        sa.Column("changed_paths", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("stats_complete", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["repository_id"], ["code_repositories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("repository_id", "revision", name="uq_code_commits_repository_revision"),
    )
    op.create_index(op.f("ix_code_commits_author_name"), "code_commits", ["author_name"], unique=False)
    op.create_index("ix_code_commits_committed_at", "code_commits", ["committed_at"], unique=False)
    op.create_index(op.f("ix_code_commits_repository_id"), "code_commits", ["repository_id"], unique=False)
    op.create_table(
        "item_tags",
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["tags.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("item_id", "tag_id"),
    )
    op.create_table(
        "update_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_update_logs_item_id"), "update_logs", ["item_id"], unique=False)
    op.create_index(op.f("ix_update_logs_occurred_at"), "update_logs", ["occurred_at"], unique=False)
    op.create_table(
        "worklogs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("content", sa.String(length=255), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_worklogs_dept_id"), "worklogs", ["dept_id"], unique=False)
    op.create_index(op.f("ix_worklogs_item_id"), "worklogs", ["item_id"], unique=False)
    op.create_index(op.f("ix_worklogs_project_id"), "worklogs", ["project_id"], unique=False)
    op.create_index("ix_worklogs_user_date", "worklogs", ["user_id", "work_date"], unique=False)
    op.create_index(op.f("ix_worklogs_user_id"), "worklogs", ["user_id"], unique=False)
    op.create_index("ix_worklogs_work_date", "worklogs", ["work_date"], unique=False)
    op.create_table(
        "code_commit_items",
        sa.Column("commit_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["commit_id"], ["code_commits.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("commit_id", "item_id"),
    )
    _seed_initial_data()


def downgrade() -> None:
    """回退全部表结构。"""
    op.drop_table("code_commit_items")
    op.drop_index("ix_worklogs_work_date", table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_user_id"), table_name="worklogs")
    op.drop_index("ix_worklogs_user_date", table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_project_id"), table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_item_id"), table_name="worklogs")
    op.drop_index(op.f("ix_worklogs_dept_id"), table_name="worklogs")
    op.drop_table("worklogs")
    op.drop_index(op.f("ix_update_logs_occurred_at"), table_name="update_logs")
    op.drop_index(op.f("ix_update_logs_item_id"), table_name="update_logs")
    op.drop_table("update_logs")
    op.drop_table("item_tags")
    op.drop_index(op.f("ix_code_commits_repository_id"), table_name="code_commits")
    op.drop_index("ix_code_commits_committed_at", table_name="code_commits")
    op.drop_index(op.f("ix_code_commits_author_name"), table_name="code_commits")
    op.drop_table("code_commits")
    op.drop_index(op.f("ix_attachments_item_id"), table_name="attachments")
    op.drop_table("attachments")
    op.drop_index(op.f("ix_items_type"), table_name="items")
    op.drop_index(op.f("ix_items_status"), table_name="items")
    op.drop_index("ix_items_project_status", table_name="items")
    op.drop_index(op.f("ix_items_project_id"), table_name="items")
    op.drop_index(op.f("ix_items_priority"), table_name="items")
    op.drop_index("ix_items_last_activity", table_name="items")
    op.drop_index(op.f("ix_items_external_ref"), table_name="items")
    op.drop_index("ix_items_due_date", table_name="items")
    op.drop_index(op.f("ix_items_dept_id"), table_name="items")
    op.drop_index(op.f("ix_items_deleted_at"), table_name="items")
    op.drop_index("ix_items_assignee_status", table_name="items")
    op.drop_index(op.f("ix_items_assignee_id"), table_name="items")
    op.drop_table("items")
    op.drop_index(op.f("ix_code_repositories_project_id"), table_name="code_repositories")
    op.drop_index(op.f("ix_code_repositories_name"), table_name="code_repositories")
    op.drop_index(op.f("ix_code_repositories_is_active"), table_name="code_repositories")
    op.drop_table("code_repositories")
    op.drop_table("sys_user_role")
    op.drop_index(op.f("ix_projects_name"), table_name="projects")
    op.drop_index(op.f("ix_projects_dept_id"), table_name="projects")
    op.drop_table("projects")
    op.drop_index(op.f("ix_ai_call_log_user_id"), table_name="ai_call_log")
    op.drop_index(op.f("ix_ai_call_log_usage_scene"), table_name="ai_call_log")
    op.drop_index("ix_ai_call_log_success_created", table_name="ai_call_log")
    op.drop_index("ix_ai_call_log_request_attempt", table_name="ai_call_log")
    op.drop_index("ix_ai_call_log_provider_created", table_name="ai_call_log")
    op.drop_index("ix_ai_call_log_model_created", table_name="ai_call_log")
    op.drop_index("ix_ai_call_log_created_at", table_name="ai_call_log")
    op.drop_index(op.f("ix_ai_call_log_call_type"), table_name="ai_call_log")
    op.drop_table("ai_call_log")
    op.drop_index(op.f("ix_sys_user_username"), table_name="sys_user")
    op.drop_index(op.f("ix_sys_user_dept_id"), table_name="sys_user")
    op.drop_table("sys_user")
    op.drop_table("sys_role_menu")
    op.drop_table("sys_role_dept")
    op.drop_index(op.f("ix_tags_name"), table_name="tags")
    op.drop_table("tags")
    op.drop_index(op.f("ix_sys_role_status"), table_name="sys_role")
    op.drop_index(op.f("ix_sys_role_role_key"), table_name="sys_role")
    op.drop_table("sys_role")
    op.drop_index(op.f("ix_sys_menu_status"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_route_name"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_perms"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_parent_id"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_menu_type"), table_name="sys_menu")
    op.drop_table("sys_menu")
    op.drop_index(op.f("ix_sys_dept_status"), table_name="sys_dept")
    op.drop_index(op.f("ix_sys_dept_parent_id"), table_name="sys_dept")
    op.drop_table("sys_dept")
    op.drop_index(
        "uq_ai_provider_role_fallback",
        table_name="ai_provider",
        postgresql_where=sa.text("role = 'fallback'"),
    )
    op.drop_index("uq_ai_provider_role_default", table_name="ai_provider", postgresql_where=sa.text("role = 'default'"))
    op.drop_index(op.f("ix_ai_provider_role"), table_name="ai_provider")
    op.drop_index(op.f("ix_ai_provider_name"), table_name="ai_provider")
    op.drop_index(op.f("ix_ai_provider_is_active"), table_name="ai_provider")
    op.drop_table("ai_provider")


def _seed_initial_data() -> None:
    """写入当前部门、角色、用户、菜单和 RBAC 关系。"""
    bind = op.get_bind()
    dept_rows = [
        ("元果科技", None, 0, "系统根部门"),
        ("研发部", "元果科技", 1, None),
        ("实施部", "元果科技", 2, None),
    ]
    dept_ids: dict[str, int] = {}
    dept_ancestors: dict[str, str] = {}
    for dept_name, parent_name, order_num, remark in dept_rows:
        parent_id = dept_ids.get(parent_name) if parent_name else None
        ancestors = "0" if parent_id is None else f"{dept_ancestors[parent_name]},{parent_id}"
        dept_id = bind.execute(
            sa.text(
                """
                INSERT INTO sys_dept (parent_id, ancestors, dept_name, order_num, status, remark)
                VALUES (:parent_id, :ancestors, :dept_name, :order_num, '0', :remark)
                RETURNING id
                """
            ),
            {
                "parent_id": parent_id,
                "ancestors": ancestors,
                "dept_name": dept_name,
                "order_num": order_num,
                "remark": remark,
            },
        ).scalar_one()
        dept_ids[dept_name] = dept_id
        dept_ancestors[dept_name] = ancestors

    menu_rows = [
        ("inbox", None, "待办中心", 1, "/inbox", "inbox", "C", "mdi:clipboard-text-clock-outline"),
        ("records", None, "记录管理", 2, "/records", None, "M", "mdi:archive-arrow-down-outline"),
        (
            "records_projects",
            "records",
            "项目管理",
            1,
            "/records/projects",
            "records_projects",
            "C",
            "mdi:briefcase-variant-outline",
        ),
        (
            "records_ledger",
            "records",
            "记录台账",
            2,
            "/records/ledger",
            "records_ledger",
            "C",
            "mdi:notebook-edit-outline",
        ),
        (
            "records_search",
            "records",
            "台账检索",
            3,
            "/records/search",
            "records_search",
            "C",
            "mdi:file-search-outline",
        ),
        (
            "records_board",
            "records",
            "记录看板",
            4,
            "/records/board",
            "records_board",
            "C",
            "mdi:view-column-outline",
        ),
        ("summary", None, "报表中心", 3, "/summary", None, "M", "mdi:chart-box-outline"),
        (
            "summary_reports",
            "summary",
            "周报汇总",
            1,
            "/summary/reports",
            "summary_reports",
            "C",
            "mdi:calendar-week-outline",
        ),
        (
            "summary_worklogs",
            "summary",
            "工时统计",
            2,
            "/summary/worklogs",
            "summary_worklogs",
            "C",
            "mdi:clock-edit-outline",
        ),
        ("repositories", None, "代码仓库", 4, "/repositories", None, "M", "mdi:source-repository"),
        (
            "repositories_manage",
            "repositories",
            "仓库接入",
            1,
            "/repositories/manage",
            "repositories_manage",
            "C",
            "mdi:source-repository-multiple",
        ),
        (
            "repositories_commits",
            "repositories",
            "提交记录",
            2,
            "/repositories/commits",
            "repositories_commits",
            "C",
            "mdi:source-commit",
        ),
        (
            "repositories_status",
            "repositories",
            "同步状态",
            3,
            "/repositories/status",
            "repositories_status",
            "C",
            "mdi:sync",
        ),
        ("sys", None, "系统管理", 5, "/system", None, "M", "mdi:application-cog-outline"),
        (
            "sys_dept",
            "sys",
            "部门管理",
            1,
            "/system/dept",
            "sys_dept",
            "C",
            "mdi:sitemap-outline",
        ),
        (
            "sys_user",
            "sys",
            "用户管理",
            2,
            "/system/user",
            "sys_user",
            "C",
            "mdi:account-multiple-outline",
        ),
        (
            "sys_role",
            "sys",
            "角色管理",
            3,
            "/system/role",
            "sys_role",
            "C",
            "mdi:shield-account-outline",
        ),
        (
            "sys_menu",
            "sys",
            "菜单管理",
            4,
            "/system/menu",
            "sys_menu",
            "C",
            "mdi:file-tree-outline",
        ),
        ("sys_tag", "sys", "标签管理", 5, "/system/tag", "sys_tag", "C", "mdi:tag-outline"),
        ("sys_ai", "sys", "AI 能力", 7, "/system/ai", "sys_ai", "M", "mdi:head-cog-outline"),
        (
            "sys_ai_models",
            "sys_ai",
            "模型配置",
            1,
            "/system/ai/models",
            "sys_ai_models",
            "C",
            "mdi:head-cog-outline",
        ),
        (
            "sys_ai_logs",
            "sys_ai",
            "调用记录",
            2,
            "/system/ai/logs",
            "sys_ai_logs",
            "C",
            "mdi:chart-timeline-variant",
        ),
    ]

    menu_ids: dict[str, int] = {}
    for key, parent_key, menu_name, order_num, path, route_name, menu_type, icon in menu_rows:
        parent_id = menu_ids.get(parent_key) if parent_key else None
        remark = f"{menu_name}目录" if menu_type == "M" else f"静态路由 {route_name}"
        menu_ids[key] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_menu (
                    parent_id, menu_name, order_num, path, route_name, menu_type,
                    is_cache, visible, status, perms, icon, remark
                )
                VALUES (
                    :parent_id, :menu_name, :order_num, :path, :route_name, :menu_type,
                    'Y', '0', '0', NULL, :icon, :remark
                )
                RETURNING id
                """
            ),
            {
                "parent_id": parent_id,
                "menu_name": menu_name,
                "order_num": order_num,
                "path": path,
                "route_name": route_name,
                "menu_type": menu_type,
                "icon": icon,
                "remark": remark,
            },
        ).scalar_one()

    button_rows = [
        ("sys_user", "用户新增", "system:user:add", 1),
        ("sys_user", "用户修改", "system:user:edit", 2),
        ("sys_user", "用户删除", "system:user:remove", 3),
        ("sys_role", "角色新增", "system:role:add", 1),
        ("sys_role", "角色修改", "system:role:edit", 2),
        ("sys_role", "角色删除", "system:role:remove", 3),
        ("sys_role", "分配权限", "system:role:assign", 4),
        ("sys_role", "分配用户", "system:role:member", 5),
        ("sys_menu", "菜单新增", "system:menu:add", 1),
        ("sys_menu", "菜单修改", "system:menu:edit", 2),
        ("sys_menu", "菜单删除", "system:menu:remove", 3),
        ("sys_dept", "部门新增", "system:dept:add", 1),
        ("sys_dept", "部门修改", "system:dept:edit", 2),
        ("sys_dept", "部门删除", "system:dept:remove", 3),
        ("repositories_manage", "仓库新增", "repositories:add", 1),
        ("repositories_manage", "仓库修改", "repositories:edit", 2),
        ("repositories_manage", "仓库删除", "repositories:remove", 3),
        ("repositories_manage", "手动拉取", "repositories:sync", 4),
        ("sys_ai_models", "新增配置", "ai:provider:add", 1),
        ("sys_ai_models", "编辑配置", "ai:provider:edit", 2),
        ("sys_ai_models", "删除配置", "ai:provider:remove", 3),
        ("sys_ai_models", "测试与拉取", "ai:provider:test", 4),
    ]
    button_ids: dict[str, int] = {}
    for parent_key, menu_name, perms, order_num in button_rows:
        button_ids[perms] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_menu (
                    parent_id, menu_name, order_num, menu_type, is_cache,
                    visible, status, perms, remark
                )
                VALUES (
                    :parent_id, :menu_name, :order_num, 'F', 'Y',
                    '0', '0', :perms, '按钮权限'
                )
                RETURNING id
                """
            ),
            {
                "parent_id": menu_ids[parent_key],
                "menu_name": menu_name,
                "order_num": order_num,
                "perms": perms,
            },
        ).scalar_one()

    role_rows = [
        (
            "admin",
            "系统管理员",
            1,
            "1",
            True,
            True,
            "0",
            "首次初始化创建，可在角色管理中动态调整",
        ),
        ("xoeiq", "成员", 2, "1", True, True, "0", None),
    ]
    role_ids: dict[str, int] = {}
    for role_key, role_name, role_sort, data_scope, menu_strict, dept_strict, status, remark in role_rows:
        role_ids[role_key] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_role (
                    role_name, role_key, role_sort, data_scope,
                    menu_check_strictly, dept_check_strictly, status, remark
                )
                VALUES (
                    :role_name, :role_key, :role_sort, :data_scope,
                    :menu_strict, :dept_strict, :status, :remark
                )
                RETURNING id
                """
            ),
            {
                "role_name": role_name,
                "role_key": role_key,
                "role_sort": role_sort,
                "data_scope": data_scope,
                "menu_strict": menu_strict,
                "dept_strict": dept_strict,
                "status": status,
                "remark": remark,
            },
        ).scalar_one()

    user_rows = [
        (
            "admin",
            "管理员",
            "元果科技",
            "$2b$12$yVeyhcJbTIWX88izyzYmUOjDsnn.eYmkjWXNpW4LkR4Tfx/0m6diS",
        ),
        (
            "aqiang",
            "阿强",
            "研发部",
            "$2b$12$2EfrNPbRfGVxvaPWO4rLL.OaSBdpvcdu2QFp07v.eX7WMEViWghwy",
        ),
    ]
    user_ids: dict[str, int] = {}
    for username, display_name, dept_name, hashed_password in user_rows:
        user_ids[username] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_user (
                    username, display_name, hashed_password, dept_id, is_active
                )
                VALUES (
                    :username, :display_name, :hashed_password, :dept_id, true
                )
                RETURNING id
                """
            ),
            {
                "username": username,
                "display_name": display_name,
                "hashed_password": hashed_password,
                "dept_id": dept_ids[dept_name],
            },
        ).scalar_one()

    user_role_rows = [
        ("admin", "admin"),
        ("aqiang", "xoeiq"),
    ]
    for username, role_key in user_role_rows:
        bind.execute(
            sa.text(
                """
                INSERT INTO sys_user_role (user_id, role_id)
                VALUES (:user_id, :role_id)
                """
            ),
            {
                "user_id": user_ids[username],
                "role_id": role_ids[role_key],
            },
        )

    member_menu_keys = {
        "inbox",
        "records",
        "records_projects",
        "records_ledger",
        "records_search",
        "records_board",
        "summary",
        "summary_reports",
        "summary_worklogs",
        "repositories",
        "repositories_manage",
        "repositories_commits",
        "repositories_status",
        "sys",
        "sys_tag",
        "sys_ai",
        "sys_ai_models",
        "sys_ai_logs",
    }
    member_button_perms = {
        "repositories:add",
        "repositories:edit",
        "repositories:remove",
        "repositories:sync",
        "ai:provider:add",
        "ai:provider:edit",
        "ai:provider:remove",
        "ai:provider:test",
    }
    role_menu_ids = {
        "admin": set(menu_ids.values()) | set(button_ids.values()),
        "xoeiq": {menu_ids[key] for key in member_menu_keys}
        | {button_ids[permission] for permission in member_button_perms},
    }
    for role_key, assigned_menu_ids in role_menu_ids.items():
        for menu_id in sorted(assigned_menu_ids):
            bind.execute(
                sa.text(
                    """
                    INSERT INTO sys_role_menu (role_id, menu_id)
                    VALUES (:role_id, :menu_id)
                    """
                ),
                {
                    "role_id": role_ids[role_key],
                    "menu_id": menu_id,
                },
            )
