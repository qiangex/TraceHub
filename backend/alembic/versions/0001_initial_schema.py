"""TraceHub 初始结构与初始化数据。

Revision ID: 0001
Revises:
Create Date: 2026-11-03 16:44:27.488201

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy.types import UserDefinedType

from alembic import op
from app.core.config import settings
from app.core.security import hash_password


class VectorType(UserDefinedType):
    """与 pgvector 的向量列类型保持一致，避免迁移依赖应用模型实现。"""

    cache_ok = True

    def __init__(self, dimensions: int):
        self.dimensions = dimensions

    def get_col_spec(self, **_: object) -> str:
        return f"vector({self.dimensions})"


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OPS_BUTTONS = (
    ("单位新增", "ops:unit:add", 1),
    ("单位修改", "ops:unit:edit", 2),
    ("单位删除", "ops:unit:remove", 3),
    ("单位恢复", "ops:unit:restore", 4),
    ("彻底删除", "ops:unit:purge", 5),
    ("锁定解锁", "ops:unit:lock", 6),
    ("审批删除", "ops:unit:delete-approve", 7),
    ("服务器新增", "ops:server:add", 8),
    ("服务器修改", "ops:server:edit", 9),
    ("服务器删除", "ops:server:remove", 10),
    ("部署新增", "ops:deployment:add", 11),
    ("部署修改", "ops:deployment:edit", 12),
    ("部署删除", "ops:deployment:remove", 13),
    ("数据库新增", "ops:database:add", 14),
    ("数据库修改", "ops:database:edit", 15),
    ("数据库删除", "ops:database:remove", 16),
    ("附件上传", "ops:attachment:add", 17),
    ("附件删除", "ops:attachment:remove", 18),
    ("查看密码", "ops:secret:view", 19),
    ("查看变更", "ops:change:view", 20),
    ("查看删除凭证", "ops:purge-record:view", 21),
)


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "ai_providers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("provider_type", sa.String(length=16), nullable=False),
        sa.Column("base_url", sa.String(length=512), nullable=False),
        sa.Column("api_key_encrypted", sa.Text(), nullable=True),
        sa.Column("current_model", sa.String(length=200), nullable=True),
        sa.Column("available_models", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=True),
        sa.Column("timeout_seconds", sa.Float(), nullable=False),
        sa.Column("max_tokens", sa.Integer(), server_default="2048", nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("last_test_at", sa.DateTime(), nullable=True),
        sa.Column("last_test_ok", sa.Boolean(), nullable=True),
        sa.Column("last_test_latency_ms", sa.Integer(), nullable=True),
        sa.Column("last_test_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_providers_is_active"), "ai_providers", ["is_active"], unique=False)
    op.create_index(op.f("ix_ai_providers_name"), "ai_providers", ["name"], unique=True)
    op.create_index(op.f("ix_ai_providers_role"), "ai_providers", ["role"], unique=False)
    op.create_index(
        "uq_ai_providers_role_default",
        "ai_providers",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'default'"),
    )
    op.create_index(
        "uq_ai_providers_role_fallback",
        "ai_providers",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'fallback'"),
    )
    op.create_table(
        "ai_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("total_timeout_seconds", sa.Float(), nullable=False),
        sa.Column("log_capture_bodies", sa.Boolean(), nullable=False),
        sa.Column("log_body_max_chars", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_ai_settings_singleton"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        """
        INSERT INTO ai_settings (
            id, total_timeout_seconds, log_capture_bodies, log_body_max_chars
        )
        VALUES (1, 25, false, 100000)
        """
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
        "ledger_tags",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("color", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ledger_tags_name"), "ledger_tags", ["name"], unique=True)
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
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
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
        "ai_call_logs",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("request_id", sa.String(length=40), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("usage_scene", sa.String(length=64), nullable=False),
        sa.Column("provider_id", sa.Integer(), nullable=True),
        sa.Column("provider_name", sa.String(length=128), nullable=False),
        sa.Column("requested_model", sa.String(length=200), server_default="", nullable=False),
        sa.Column("model", sa.String(length=200), nullable=False),
        sa.Column("request_url", sa.String(length=1024), nullable=True),
        sa.Column("request_method", sa.String(length=8), nullable=True),
        sa.Column("http_status", sa.Integer(), nullable=True),
        sa.Column("upstream_request_id", sa.String(length=128), nullable=True),
        sa.Column("is_stream", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("finish_reason", sa.String(length=64), nullable=True),
        sa.Column("request_body", sa.Text(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("cost_amount", sa.Numeric(precision=18, scale=8), nullable=True),
        sa.Column("cost_currency", sa.String(length=8), nullable=True),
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
        sa.ForeignKeyConstraint(["provider_id"], ["ai_providers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_call_logs_call_type"), "ai_call_logs", ["call_type"], unique=False)
    op.create_index("ix_ai_call_logs_created_at", "ai_call_logs", ["created_at"], unique=False)
    op.create_index("ix_ai_call_logs_model_created", "ai_call_logs", ["model", "created_at"], unique=False)
    op.create_index("ix_ai_call_logs_provider_created", "ai_call_logs", ["provider_id", "created_at"], unique=False)
    op.create_index("ix_ai_call_logs_request_attempt", "ai_call_logs", ["request_id", "attempt"], unique=False)
    op.create_index(
        "ix_ai_call_logs_requested_model_created", "ai_call_logs", ["requested_model", "created_at"], unique=False
    )
    op.create_index("ix_ai_call_logs_success_created", "ai_call_logs", ["success", "created_at"], unique=False)
    op.create_index("ix_ai_call_logs_upstream_request_id", "ai_call_logs", ["upstream_request_id"], unique=False)
    op.create_index(op.f("ix_ai_call_logs_usage_scene"), "ai_call_logs", ["usage_scene"], unique=False)
    op.create_index(op.f("ix_ai_call_logs_user_id"), "ai_call_logs", ["user_id"], unique=False)
    op.create_table(
        "ledger_projects",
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
    op.create_index(op.f("ix_ledger_projects_dept_id"), "ledger_projects", ["dept_id"], unique=False)
    op.create_index(op.f("ix_ledger_projects_name"), "ledger_projects", ["name"], unique=True)
    op.create_table(
        "sys_user_role",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["sys_role.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )
    op.create_table(
        "ledger_items",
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
        sa.Column("ai_meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assignee_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["ledger_projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reporter_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ledger_items_assignee_id"), "ledger_items", ["assignee_id"], unique=False)
    op.create_index("ix_ledger_items_assignee_status", "ledger_items", ["assignee_id", "status"], unique=False)
    op.create_index(op.f("ix_ledger_items_deleted_at"), "ledger_items", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ledger_items_dept_id"), "ledger_items", ["dept_id"], unique=False)
    op.create_index("ix_ledger_items_due_date", "ledger_items", ["due_date"], unique=False)
    op.create_index("ix_ledger_items_last_activity", "ledger_items", ["last_activity_at"], unique=False)
    op.create_index(op.f("ix_ledger_items_priority"), "ledger_items", ["priority"], unique=False)
    op.create_index(op.f("ix_ledger_items_project_id"), "ledger_items", ["project_id"], unique=False)
    op.create_index("ix_ledger_items_project_status", "ledger_items", ["project_id", "status"], unique=False)
    op.create_index(op.f("ix_ledger_items_status"), "ledger_items", ["status"], unique=False)
    op.create_index(op.f("ix_ledger_items_type"), "ledger_items", ["type"], unique=False)
    op.create_table(
        "library_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("current_version_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["ledger_projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_library_documents_deleted_at"), "library_documents", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_library_documents_dept_id"), "library_documents", ["dept_id"], unique=False)
    op.create_index(op.f("ix_library_documents_project_id"), "library_documents", ["project_id"], unique=False)
    op.create_index(op.f("ix_library_documents_status"), "library_documents", ["status"], unique=False)
    op.create_index(op.f("ix_library_documents_uploader_id"), "library_documents", ["uploader_id"], unique=False)
    op.create_table(
        "ledger_attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ledger_attachments_item_id"), "ledger_attachments", ["item_id"], unique=False)
    op.create_table(
        "ledger_item_tags",
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("tag_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tag_id"], ["ledger_tags.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("item_id", "tag_id"),
    )
    op.create_table(
        "library_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("preview_key", sa.String(length=512), nullable=True),
        sa.Column("searchable_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("sheet_preview_key", sa.String(length=512), nullable=True),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("extension", sa.String(length=24), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("preview_status", sa.String(length=24), nullable=False),
        sa.Column("ocr_status", sa.String(length=24), nullable=False),
        sa.Column("index_status", sa.String(length=24), nullable=False),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("match_reason", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version_note", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "version_no", name="uq_library_version_no"),
    )
    op.create_index(
        op.f("ix_library_versions_document_id"), "library_versions", ["document_id"], unique=False
    )
    op.create_index(op.f("ix_library_versions_sha256"), "library_versions", ["sha256"], unique=False)
    op.create_index(op.f("ix_library_versions_status"), "library_versions", ["status"], unique=False)
    op.create_index(
        "ix_library_versions_doc_created", "library_versions", ["document_id", "created_at"], unique=False
    )
    op.create_foreign_key(
        "fk_library_documents_current_version",
        "library_documents",
        "library_versions",
        ["current_version_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_table(
        "ledger_update_logs",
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
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ledger_update_logs_item_id"), "ledger_update_logs", ["item_id"], unique=False)
    op.create_index(op.f("ix_ledger_update_logs_occurred_at"), "ledger_update_logs", ["occurred_at"], unique=False)
    op.create_table(
        "ledger_worklogs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.String(length=255), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["ledger_projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ledger_worklogs_dept_id"), "ledger_worklogs", ["dept_id"], unique=False)
    op.create_index(op.f("ix_ledger_worklogs_item_id"), "ledger_worklogs", ["item_id"], unique=False)
    op.create_index(op.f("ix_ledger_worklogs_project_id"), "ledger_worklogs", ["project_id"], unique=False)
    op.create_index("ix_ledger_worklogs_user_date", "ledger_worklogs", ["user_id", "work_date"], unique=False)
    op.create_index(op.f("ix_ledger_worklogs_user_id"), "ledger_worklogs", ["user_id"], unique=False)
    op.create_index("ix_ledger_worklogs_work_date", "ledger_worklogs", ["work_date"], unique=False)
    op.create_table(
        "library_import_tasks",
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
        sa.Column("commit_attempt", sa.String(length=32), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["assignee_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["ledger_projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["requested_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["version_id"], ["library_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_library_import_tasks_batch", "library_import_tasks", ["batch_id", "created_at"], unique=False)
    op.create_index(op.f("ix_library_import_tasks_batch_id"), "library_import_tasks", ["batch_id"], unique=False)
    op.create_index(op.f("ix_library_import_tasks_dept_id"), "library_import_tasks", ["dept_id"], unique=False)
    op.create_index(
        op.f("ix_library_import_tasks_document_id"), "library_import_tasks", ["document_id"], unique=False
    )
    op.create_index(op.f("ix_library_import_tasks_project_id"), "library_import_tasks", ["project_id"], unique=False)
    op.create_index(
        op.f("ix_library_import_tasks_requested_by"), "library_import_tasks", ["requested_by"], unique=False
    )
    op.create_index(op.f("ix_library_import_tasks_status"), "library_import_tasks", ["status"], unique=False)
    op.create_index(
        "ix_library_import_tasks_status_created", "library_import_tasks", ["status", "created_at"], unique=False
    )
    op.create_index(op.f("ix_library_import_tasks_version_id"), "library_import_tasks", ["version_id"], unique=False)
    op.create_table(
        "library_chunks",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("locator", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("page", sa.Integer(), nullable=True),
        sa.Column("sheet_name", sa.String(length=255), nullable=True),
        sa.Column("row_from", sa.Integer(), nullable=True),
        sa.Column("row_to", sa.Integer(), nullable=True),
        sa.Column("ocr_used", sa.Boolean(), nullable=False),
        sa.Column("embedding_model", sa.String(length=128), nullable=True),
        sa.Column("embedding", VectorType(512), nullable=True),
        sa.ForeignKeyConstraint(["version_id"], ["library_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "seq", name="uq_library_chunk_seq"),
    )
    op.create_index("ix_library_chunks_version", "library_chunks", ["version_id"], unique=False)
    op.create_index(op.f("ix_library_chunks_page"), "library_chunks", ["page"], unique=False)
    op.create_table(
        "library_events",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_library_events_document", "library_events", ["document_id", "created_at"], unique=False
    )
    op.create_table(
        "library_item_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("version_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("relation_type", sa.String(length=24), nullable=False),
        sa.Column("locator", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("quote", sa.Text(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["document_id"], ["library_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("version_id", "item_id", "relation_type", name="uq_library_item_link"),
    )
    op.create_index(
        op.f("ix_library_item_links_document_id"), "library_item_links", ["document_id"], unique=False
    )
    op.create_index(
        op.f("ix_library_item_links_version_id"), "library_item_links", ["version_id"], unique=False
    )
    op.create_index("ix_library_item_links_item", "library_item_links", ["item_id"], unique=False)
    op.create_table(
        "library_drafts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("batch_id", sa.String(length=40), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("extension", sa.String(length=24), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("version_note", sa.Text(), nullable=True),
        sa.Column("extracted_text", sa.Text(), nullable=True),
        sa.Column("chunks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("preview_key", sa.String(length=512), nullable=True),
        sa.Column("searchable_pdf_key", sa.String(length=512), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("candidate_document_id", sa.Integer(), nullable=True),
        sa.Column("resolved_document_id", sa.Integer(), nullable=True),
        sa.Column("resolved_version_id", sa.Integer(), nullable=True),
        sa.Column("match_score", sa.Float(), nullable=True),
        sa.Column("match_reason", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["candidate_document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["ledger_projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_document_id"], ["library_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["resolved_version_id"], ["library_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_library_drafts_batch_id"), "library_drafts", ["batch_id"], unique=False)
    op.create_index(op.f("ix_library_drafts_dept_id"), "library_drafts", ["dept_id"], unique=False)
    op.create_index(op.f("ix_library_drafts_project_id"), "library_drafts", ["project_id"], unique=False)
    op.create_index(op.f("ix_library_drafts_sha256"), "library_drafts", ["sha256"], unique=False)
    op.create_index(op.f("ix_library_drafts_status"), "library_drafts", ["status"], unique=False)
    op.create_table(
        "library_import_items",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=True),
        sa.Column("item_code", sa.String(length=32), nullable=False),
        sa.Column("item_title", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["ledger_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["task_id"], ["library_import_tasks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_id", "item_id", name="uq_library_import_item"),
    )
    op.create_index(
        op.f("ix_library_import_items_item_id"), "library_import_items", ["item_id"], unique=False
    )
    op.create_index(
        op.f("ix_library_import_items_task_id"), "library_import_items", ["task_id"], unique=False
    )
    op.create_table(
        "library_jobs",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("draft_id", sa.Integer(), nullable=True),
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("available_at", sa.DateTime(), nullable=False),
        sa.Column("locked_by", sa.String(length=128), nullable=True),
        sa.Column("lease_until", sa.DateTime(), nullable=True),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["draft_id"], ["library_drafts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["version_id"], ["library_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_library_jobs_lease", "library_jobs", ["status", "lease_until"], unique=False)
    op.create_index("ix_library_jobs_ready", "library_jobs", ["status", "available_at"], unique=False)
    op.create_index(
        "uq_library_jobs_active_reprocess",
        "library_jobs",
        ["version_id"],
        unique=True,
        postgresql_where=sa.text("kind = 'reprocess' AND status IN ('queued', 'running')"),
    )
    op.create_index(op.f("ix_library_jobs_draft_id"), "library_jobs", ["draft_id"], unique=False)
    op.create_index(
        op.f("ix_library_jobs_version_id"), "library_jobs", ["version_id"], unique=False
    )
    op.create_table(
        "ops_units",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("short_name", sa.String(length=128), nullable=True),
        sa.Column("unit_type", sa.String(length=32), nullable=False),
        sa.Column("industry", sa.String(length=64), nullable=True),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("dept_id", sa.Integer(), nullable=False),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("contact_name", sa.String(length=64), nullable=True),
        sa.Column("contact_phone", sa.String(length=32), nullable=True),
        sa.Column("contact_email", sa.String(length=255), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("is_locked", sa.Boolean(), nullable=False),
        sa.Column("locked_at", sa.DateTime(), nullable=True),
        sa.Column("locked_by_id", sa.Integer(), nullable=True),
        sa.Column("delete_requested_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), nullable=True),
        sa.Column("purge_after", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["dept_id"], ["sys_dept.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["locked_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["owner_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_units_code"), "ops_units", ["code"], unique=True)
    op.create_index(op.f("ix_ops_units_created_by_id"), "ops_units", ["created_by_id"], unique=False)
    op.create_index(op.f("ix_ops_units_delete_requested_at"), "ops_units", ["delete_requested_at"], unique=False)
    op.create_index(op.f("ix_ops_units_deleted_at"), "ops_units", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ops_units_dept_id"), "ops_units", ["dept_id"], unique=False)
    op.create_index("ix_ops_units_dept_status", "ops_units", ["dept_id", "status"], unique=False)
    op.create_index(op.f("ix_ops_units_is_locked"), "ops_units", ["is_locked"], unique=False)
    op.create_index(op.f("ix_ops_units_name"), "ops_units", ["name"], unique=False)
    op.create_index(op.f("ix_ops_units_owner_id"), "ops_units", ["owner_id"], unique=False)
    op.create_index("ix_ops_units_owner_status", "ops_units", ["owner_id", "status"], unique=False)
    op.create_index(op.f("ix_ops_units_purge_after"), "ops_units", ["purge_after"], unique=False)
    op.create_index(op.f("ix_ops_units_status"), "ops_units", ["status"], unique=False)

    op.create_table(
        "ops_servers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("environment_type", sa.String(length=24), nullable=False),
        sa.Column("server_type", sa.String(length=24), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=False),
        sa.Column("ssh_port", sa.Integer(), nullable=False),
        sa.Column("os", sa.String(length=128), nullable=True),
        sa.Column("login_username", sa.String(length=128), nullable=True),
        sa.Column("secret_encrypted", sa.Text(), nullable=True),
        sa.Column("secret_updated_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_servers_deleted_at"), "ops_servers", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ops_servers_environment_type"), "ops_servers", ["environment_type"], unique=False)
    op.create_index(op.f("ix_ops_servers_status"), "ops_servers", ["status"], unique=False)
    op.create_index(op.f("ix_ops_servers_unit_id"), "ops_servers", ["unit_id"], unique=False)

    op.create_table(
        "ops_databases",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.Integer(), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("db_type", sa.String(length=32), nullable=False),
        sa.Column("host", sa.String(length=255), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("database_name", sa.String(length=128), nullable=False),
        sa.Column("username", sa.String(length=128), nullable=True),
        sa.Column("secret_encrypted", sa.Text(), nullable=True),
        sa.Column("secret_updated_at", sa.DateTime(), nullable=True),
        sa.Column("version", sa.String(length=64), nullable=True),
        sa.Column("purpose", sa.String(length=255), nullable=True),
        sa.Column("backup_policy", sa.String(length=255), nullable=True),
        sa.Column("last_backup_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["server_id"], ["ops_servers.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_databases_deleted_at"), "ops_databases", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ops_databases_server_id"), "ops_databases", ["server_id"], unique=False)
    op.create_index(op.f("ix_ops_databases_status"), "ops_databases", ["status"], unique=False)
    op.create_index(op.f("ix_ops_databases_unit_id"), "ops_databases", ["unit_id"], unique=False)

    op.create_table(
        "ops_deployments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("server_id", sa.Integer(), nullable=False),
        sa.Column("app_name", sa.String(length=128), nullable=False),
        sa.Column("app_version", sa.String(length=64), nullable=True),
        sa.Column("install_path", sa.String(length=512), nullable=True),
        sa.Column("deployer_id", sa.Integer(), nullable=True),
        sa.Column("deployer_name", sa.String(length=128), nullable=True),
        sa.Column("deployed_at", sa.DateTime(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["deployer_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["server_id"], ["ops_servers.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_deployments_app_name"), "ops_deployments", ["app_name"], unique=False)
    op.create_index(op.f("ix_ops_deployments_deleted_at"), "ops_deployments", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ops_deployments_server_id"), "ops_deployments", ["server_id"], unique=False)
    op.create_index(op.f("ix_ops_deployments_status"), "ops_deployments", ["status"], unique=False)
    op.create_index(op.f("ix_ops_deployments_unit_id"), "ops_deployments", ["unit_id"], unique=False)

    op.create_table(
        "ops_deployment_databases",
        sa.Column("deployment_id", sa.Integer(), nullable=False),
        sa.Column("database_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["database_id"], ["ops_databases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["deployment_id"], ["ops_deployments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("deployment_id", "database_id"),
    )

    op.create_table(
        "ops_attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("uploader_id", sa.Integer(), nullable=True),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_key", sa.String(length=512), nullable=False),
        sa.Column("content_type", sa.String(length=128), nullable=True),
        sa.Column("size", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.Column("deleted_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["deleted_by_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_attachments_deleted_at"), "ops_attachments", ["deleted_at"], unique=False)
    op.create_index(op.f("ix_ops_attachments_unit_id"), "ops_attachments", ["unit_id"], unique=False)

    op.create_table(
        "ops_change_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("entity_type", sa.String(length=24), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("entity_label", sa.String(length=255), nullable=False),
        sa.Column("change_group_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("field", sa.String(length=64), nullable=True),
        sa.Column("label", sa.String(length=64), nullable=True),
        sa.Column("old_value", sa.Text(), nullable=True),
        sa.Column("new_value", sa.Text(), nullable=True),
        sa.Column("is_secret", sa.Boolean(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_name", sa.String(length=128), nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ops_change_logs_action"), "ops_change_logs", ["action"], unique=False)
    op.create_index(
        op.f("ix_ops_change_logs_change_group_id"),
        "ops_change_logs",
        ["change_group_id"],
        unique=False,
    )
    op.create_index(op.f("ix_ops_change_logs_entity_id"), "ops_change_logs", ["entity_id"], unique=False)
    op.create_index(op.f("ix_ops_change_logs_entity_type"), "ops_change_logs", ["entity_type"], unique=False)
    op.create_index(op.f("ix_ops_change_logs_occurred_at"), "ops_change_logs", ["occurred_at"], unique=False)
    op.create_index(op.f("ix_ops_change_logs_unit_id"), "ops_change_logs", ["unit_id"], unique=False)
    op.create_index(
        "ix_ops_change_logs_unit_time",
        "ops_change_logs",
        ["unit_id", "occurred_at"],
        unique=False,
    )

    op.create_table(
        "ops_delete_requests",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("requester_id", sa.Integer(), nullable=True),
        sa.Column("requester_name", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("reviewer_name", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("is_self_approved", sa.Boolean(), nullable=False),
        sa.Column("requested_at", sa.DateTime(), nullable=False),
        sa.Column("requester_read_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["requester_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_ops_delete_requests_requester_notice",
        "ops_delete_requests",
        ["requester_id", "status", "requester_read_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_delete_requests_requested_at"),
        "ops_delete_requests",
        ["requested_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_delete_requests_status"),
        "ops_delete_requests",
        ["status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_delete_requests_unit_id"),
        "ops_delete_requests",
        ["unit_id"],
        unique=False,
    )
    op.create_index(
        "uq_ops_delete_requests_pending_unit",
        "ops_delete_requests",
        ["unit_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "ops_purge_records",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("certificate_no", sa.String(length=64), nullable=False),
        sa.Column("unit_id_snapshot", sa.Integer(), nullable=False),
        sa.Column("unit_code_snapshot", sa.String(length=64), nullable=True),
        sa.Column("unit_name_snapshot", sa.String(length=255), nullable=False),
        sa.Column("unit_dept_id_snapshot", sa.Integer(), nullable=True),
        sa.Column("unit_owner_id_snapshot", sa.Integer(), nullable=True),
        sa.Column("unit_created_by_id_snapshot", sa.Integer(), nullable=True),
        sa.Column("request_id_snapshot", sa.Integer(), nullable=True),
        sa.Column("requester_id", sa.Integer(), nullable=True),
        sa.Column("requester_name", sa.String(length=128), nullable=True),
        sa.Column("requested_at", sa.DateTime(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("reviewer_id", sa.Integer(), nullable=True),
        sa.Column("reviewer_name", sa.String(length=128), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column("is_self_approved", sa.Boolean(), nullable=False),
        sa.Column("purged_by_id", sa.Integer(), nullable=True),
        sa.Column("purged_by_name", sa.String(length=128), nullable=False),
        sa.Column("purged_at", sa.DateTime(), nullable=False),
        sa.Column("server_count", sa.Integer(), nullable=False),
        sa.Column("deployment_count", sa.Integer(), nullable=False),
        sa.Column("database_count", sa.Integer(), nullable=False),
        sa.Column("attachment_count", sa.Integer(), nullable=False),
        sa.Column("change_log_count", sa.Integer(), nullable=False),
        sa.Column("pending_storage_keys", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_ops_purge_records_certificate_no"),
        "ops_purge_records",
        ["certificate_no"],
        unique=True,
    )
    op.create_index(
        op.f("ix_ops_purge_records_purged_at"),
        "ops_purge_records",
        ["purged_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_purge_records_unit_id_snapshot"),
        "ops_purge_records",
        ["unit_id_snapshot"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_purge_records_unit_dept_id_snapshot"),
        "ops_purge_records",
        ["unit_dept_id_snapshot"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_purge_records_unit_owner_id_snapshot"),
        "ops_purge_records",
        ["unit_owner_id_snapshot"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ops_purge_records_unit_created_by_id_snapshot"),
        "ops_purge_records",
        ["unit_created_by_id_snapshot"],
        unique=False,
    )

    for column in ("title", "description", "raw_text"):
        op.execute(f"CREATE INDEX ix_ledger_items_{column}_trgm ON ledger_items USING gin ({column} gin_trgm_ops)")
    op.execute(
        "CREATE INDEX ix_library_chunks_embedding_hnsw "
        "ON library_chunks USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute(
        "CREATE INDEX ix_library_chunks_content_trgm ON library_chunks USING gin (content gin_trgm_ops)"
    )

    _seed_initial_data()
    _seed_ops_menus()


def _seed_initial_data() -> None:
    """写入部门、标签、角色、用户、菜单和 RBAC 关系。"""
    development = settings.environment == "development"
    development_or_test = settings.environment in {"development", "test"}
    initial_admin_password = settings.initial_admin_password
    if not development_or_test and not initial_admin_password:
        raise RuntimeError("生产环境首次迁移必须设置 TRACEHUB_INITIAL_ADMIN_PASSWORD")

    bind = op.get_bind()

    tag_rows = [
        ("性能", "#F56C6C"),
        ("界面", "#409EFF"),
        ("权限", "#E6A23C"),
        ("数据", "#67C23A"),
    ]
    for name, color in tag_rows:
        bind.execute(
            sa.text(
                """
                INSERT INTO ledger_tags (name, color)
                VALUES (:name, :color)
                ON CONFLICT (name) DO NOTHING
                """
            ),
            {"name": name, "color": color},
        )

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
        ("inbox", None, "今日行动", 1, "/inbox", "inbox", "C", "mdi:timeline-clock-outline", None, None),
        (
            "search",
            None,
            "智能检索",
            2,
            "/search",
            "search",
            "C",
            "mdi:file-search-outline",
            "views/search/index.vue",
            None,
        ),
        ("ledger", None, "台账管理", 3, "/ledger", None, "M", "mdi:archive-arrow-down-outline", None, None),
        (
            "ledger_projects",
            "ledger",
            "项目管理",
            1,
            "/ledger/projects",
            "ledger_projects",
            "C",
            "mdi:briefcase-variant-outline",
            None,
            None,
        ),
        (
            "ledger_items",
            "ledger",
            "记录台账",
            2,
            "/ledger/items",
            "ledger_items",
            "C",
            "mdi:notebook-edit-outline",
            None,
            None,
        ),
        (
            "ledger_board",
            "ledger",
            "记录看板",
            3,
            "/ledger/board",
            "ledger_board",
            "C",
            "mdi:view-column-outline",
            None,
            None,
        ),
        (
            "library",
            None,
            "资料库",
            4,
            "/library",
            None,
            "M",
            "mdi:bookshelf",
            None,
            None,
        ),
        (
            "library_documents",
            "library",
            "资料文档",
            1,
            "/library/documents",
            "library_documents",
            "C",
            "mdi:file-document-multiple-outline",
            "views/library/documents/index.vue",
            "项目资料、版本和记录依据",
        ),
        (
            "library_imports",
            "library",
            "导入任务",
            2,
            "/library/imports",
            "library_imports",
            "C",
            "mdi:file-import-outline",
            "views/library/imports/index.vue",
            "批量导入资料版本，跟踪解析进度和生成记录",
        ),
        ("summary", None, "报表中心", 5, "/summary", None, "M", "mdi:chart-box-outline", None, None),
        (
            "summary_worklogs",
            "summary",
            "工时统计",
            1,
            "/summary/worklogs",
            "summary_worklogs",
            "C",
            "mdi:clock-edit-outline",
            None,
            None,
        ),
        (
            "summary_reports",
            "summary",
            "周报汇总",
            2,
            "/summary/reports",
            "summary_reports",
            "C",
            "mdi:calendar-week-outline",
            None,
            None,
        ),
        ("sys", None, "系统管理", 6, "/system", None, "M", "mdi:application-cog-outline", None, None),
        (
            "sys_dept",
            "sys",
            "部门管理",
            1,
            "/system/dept",
            "sys_dept",
            "C",
            "mdi:sitemap-outline",
            None,
            None,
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
            None,
            None,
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
            None,
            None,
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
            None,
            None,
        ),
        ("sys_tag", "sys", "标签管理", 5, "/system/tag", "sys_tag", "C", "mdi:tag-outline", None, None),
        ("sys_ai", "sys", "AI 能力", 6, "/system/ai", "sys_ai", "M", "mdi:head-cog-outline", None, None),
        (
            "sys_ai_models",
            "sys_ai",
            "模型配置",
            1,
            "/system/ai/models",
            "sys_ai_models",
            "C",
            "mdi:head-cog-outline",
            None,
            None,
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
            None,
            None,
        ),
    ]

    menu_ids: dict[str, int] = {}
    for (
        key,
        parent_key,
        menu_name,
        order_num,
        path,
        route_name,
        menu_type,
        icon,
        component,
        remark,
    ) in menu_rows:
        parent_id = menu_ids.get(parent_key) if parent_key else None
        menu_ids[key] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_menu (
                    parent_id, menu_name, order_num, path, route_name, component, menu_type,
                    is_cache, visible, status, perms, icon, remark
                )
                VALUES (
                    :parent_id, :menu_name, :order_num, :path, :route_name, :component, :menu_type,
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
                "component": component,
                "menu_type": menu_type,
                "icon": icon,
                "remark": remark or (f"{menu_name}目录" if menu_type == "M" else f"静态路由 {route_name}"),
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
        ("sys_ai_models", "新增配置", "ai:provider:add", 1),
        ("sys_ai_models", "编辑配置", "ai:provider:edit", 2),
        ("sys_ai_models", "删除配置", "ai:provider:remove", 3),
        ("sys_ai_models", "拉取模型", "ai:provider:test", 4),
        ("ledger_items", "记录新增", "ledger:item:add", 1),
        ("ledger_items", "记录修改", "ledger:item:edit", 2),
        ("ledger_items", "记录删除", "ledger:item:remove", 3),
        ("summary_worklogs", "工时新增", "ledger:worklog:add", 1),
        ("summary_worklogs", "工时修改", "ledger:worklog:edit", 2),
        ("summary_worklogs", "工时删除", "ledger:worklog:remove", 3),
        ("ledger_items", "附件上传", "ledger:attachment:add", 4),
        ("ledger_items", "附件删除", "ledger:attachment:remove", 5),
        ("ledger_projects", "项目新增", "ledger:project:add", 1),
        ("ledger_projects", "项目修改", "ledger:project:edit", 2),
        ("ledger_projects", "项目删除", "ledger:project:remove", 3),
        ("sys_tag", "标签新增", "system:tag:add", 1),
        ("sys_tag", "标签修改", "system:tag:edit", 2),
        ("sys_tag", "标签删除", "system:tag:remove", 3),
        ("library_documents", "资料上传", "library:document:upload", 1),
        ("library_documents", "资料编辑", "library:document:edit", 2),
        ("library_documents", "资料删除", "library:document:remove", 3),
        ("library_documents", "资料关联", "library:link:add", 4),
        ("library_documents", "解除关联", "library:link:remove", 5),
        ("library_imports", "创建导入", "library:import:add", 1),
        ("library_imports", "重试导入", "library:import:retry", 2),
        ("library_imports", "确认入库", "library:import:commit", 3),
        ("sys_ai_logs", "查看调用记录", "ai:log:view", 1),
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
        ("xoeiq", "成员", 2, "5", True, True, "0", None),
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

    if development_or_test:
        admin_hash = "$2b$12$cSPky223.75roEdgZUa68u2YKStReHBQ7mqrYuClWHSWMIslOJlTq"
    elif initial_admin_password:
        admin_hash = hash_password(initial_admin_password)
    else:
        raise RuntimeError("生产环境首次迁移必须设置 TRACEHUB_INITIAL_ADMIN_PASSWORD")
    user_rows = [("admin", "管理员", "元果科技", admin_hash, True)]
    if development:
        user_rows.append((
            "aqiang", "阿强", "研发部", "$2b$12$2EfrNPbRfGVxvaPWO4rLL.OaSBdpvcdu2QFp07v.eX7WMEViWghwy", True,
        ))
    user_ids: dict[str, int] = {}
    for username, display_name, dept_name, hashed_password, is_active in user_rows:
        user_ids[username] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_user (
                    username, display_name, hashed_password, dept_id, is_active
                )
                VALUES (
                    :username, :display_name, :hashed_password, :dept_id, :is_active
                )
                RETURNING id
                """
            ),
            {
                "username": username,
                "display_name": display_name,
                "hashed_password": hashed_password,
                "is_active": is_active,
                "dept_id": dept_ids[dept_name],
            },
        ).scalar_one()

    user_role_rows = [("admin", "admin")]
    if development:
        user_role_rows.append(("aqiang", "xoeiq"))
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
        "search",
        "ledger",
        "ledger_projects",
        "ledger_items",
        "ledger_board",
        "library",
        "library_documents",
        "library_imports",
        "summary",
        "summary_worklogs",
        "summary_reports",
        "sys",
        "sys_tag",
    }
    member_button_perms = {
        "ledger:item:add",
        "ledger:item:edit",
        "ledger:item:remove",
        "ledger:worklog:add",
        "ledger:worklog:edit",
        "ledger:worklog:remove",
        "ledger:attachment:add",
        "ledger:attachment:remove",
        "ledger:project:add",
        "ledger:project:edit",
        "ledger:project:remove",
        "library:document:upload",
        "library:document:edit",
        "library:document:remove",
        "library:link:add",
        "library:link:remove",
        "library:import:add",
        "library:import:retry",
        "library:import:commit",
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


def _seed_ops_menus() -> None:
    """写入运维档案菜单和按钮权限，并授权给系统管理员角色。"""
    bind = op.get_bind()
    # 运维档案插在资料库之后、报表与系统管理之前，原有两项依次后移。
    bind.execute(sa.text("UPDATE sys_menu SET order_num = 6 WHERE path = '/summary'"))
    bind.execute(sa.text("UPDATE sys_menu SET order_num = 7 WHERE path = '/system'"))
    parent_id = bind.execute(
        sa.text(
            """
            INSERT INTO sys_menu (
                parent_id, menu_name, order_num, path, route_name, component, menu_type,
                is_cache, visible, status, perms, icon, remark
            )
            VALUES (
                NULL, '运维档案', 5, '/ops', NULL, NULL, 'M',
                'Y', '0', '0', NULL, 'mdi:shield-lock-outline', '运维档案目录'
            )
            RETURNING id
            """
        )
    ).scalar_one()
    page_id = bind.execute(
        sa.text(
            """
            INSERT INTO sys_menu (
                parent_id, menu_name, order_num, path, route_name, component, menu_type,
                is_cache, visible, status, perms, icon, remark
            )
            VALUES (
                :parent_id, '运维单位', 1, '/ops/units', 'ops_units',
                'views/ops/units/index.vue', 'C', 'Y', '0', '0', NULL,
                'mdi:database-outline', '静态路由 ops_units'
            )
            RETURNING id
            """
        ),
        {"parent_id": parent_id},
    ).scalar_one()

    button_ids: list[int] = []
    for menu_name, perms, order_num in OPS_BUTTONS:
        button_id = bind.execute(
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
            {"parent_id": page_id, "menu_name": menu_name, "order_num": order_num, "perms": perms},
        ).scalar_one()
        button_ids.append(button_id)

    admin_role_id = bind.execute(
        sa.text("SELECT id FROM sys_role WHERE role_key = 'admin'")
    ).scalar_one_or_none()
    if admin_role_id is None:
        return
    for menu_id in [parent_id, page_id, *button_ids]:
        bind.execute(
            sa.text(
                """
                INSERT INTO sys_role_menu (role_id, menu_id)
                VALUES (:role_id, :menu_id)
                ON CONFLICT DO NOTHING
                """
            ),
            {"role_id": admin_role_id, "menu_id": menu_id},
        )


def downgrade() -> None:
    """Downgrade schema."""
    # ### commands auto generated by Alembic - please adjust! ###
    op.drop_index(op.f("ix_ops_purge_records_unit_id_snapshot"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_unit_created_by_id_snapshot"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_unit_owner_id_snapshot"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_unit_dept_id_snapshot"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_purged_at"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_certificate_no"), table_name="ops_purge_records")
    op.drop_table("ops_purge_records")
    op.drop_index("uq_ops_delete_requests_pending_unit", table_name="ops_delete_requests")
    op.drop_index(
        "ix_ops_delete_requests_requester_notice",
        table_name="ops_delete_requests",
    )
    op.drop_index(op.f("ix_ops_delete_requests_unit_id"), table_name="ops_delete_requests")
    op.drop_index(op.f("ix_ops_delete_requests_status"), table_name="ops_delete_requests")
    op.drop_index(op.f("ix_ops_delete_requests_requested_at"), table_name="ops_delete_requests")
    op.drop_table("ops_delete_requests")
    op.drop_index("ix_ops_change_logs_unit_time", table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_unit_id"), table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_occurred_at"), table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_entity_type"), table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_entity_id"), table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_change_group_id"), table_name="ops_change_logs")
    op.drop_index(op.f("ix_ops_change_logs_action"), table_name="ops_change_logs")
    op.drop_table("ops_change_logs")
    op.drop_index(op.f("ix_ops_attachments_unit_id"), table_name="ops_attachments")
    op.drop_index(op.f("ix_ops_attachments_deleted_at"), table_name="ops_attachments")
    op.drop_table("ops_attachments")
    op.drop_table("ops_deployment_databases")
    op.drop_index(op.f("ix_ops_deployments_unit_id"), table_name="ops_deployments")
    op.drop_index(op.f("ix_ops_deployments_status"), table_name="ops_deployments")
    op.drop_index(op.f("ix_ops_deployments_server_id"), table_name="ops_deployments")
    op.drop_index(op.f("ix_ops_deployments_deleted_at"), table_name="ops_deployments")
    op.drop_index(op.f("ix_ops_deployments_app_name"), table_name="ops_deployments")
    op.drop_table("ops_deployments")
    op.drop_index(op.f("ix_ops_databases_unit_id"), table_name="ops_databases")
    op.drop_index(op.f("ix_ops_databases_status"), table_name="ops_databases")
    op.drop_index(op.f("ix_ops_databases_server_id"), table_name="ops_databases")
    op.drop_index(op.f("ix_ops_databases_deleted_at"), table_name="ops_databases")
    op.drop_table("ops_databases")
    op.drop_index(op.f("ix_ops_servers_unit_id"), table_name="ops_servers")
    op.drop_index(op.f("ix_ops_servers_status"), table_name="ops_servers")
    op.drop_index(op.f("ix_ops_servers_environment_type"), table_name="ops_servers")
    op.drop_index(op.f("ix_ops_servers_deleted_at"), table_name="ops_servers")
    op.drop_table("ops_servers")
    op.drop_index(op.f("ix_ops_units_status"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_purge_after"), table_name="ops_units")
    op.drop_index("ix_ops_units_owner_status", table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_owner_id"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_name"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_is_locked"), table_name="ops_units")
    op.drop_index("ix_ops_units_dept_status", table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_dept_id"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_deleted_at"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_delete_requested_at"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_created_by_id"), table_name="ops_units")
    op.drop_index(op.f("ix_ops_units_code"), table_name="ops_units")
    op.drop_table("ops_units")
    op.drop_index(op.f("ix_library_jobs_version_id"), table_name="library_jobs")
    op.drop_index(op.f("ix_library_jobs_draft_id"), table_name="library_jobs")
    op.drop_index("uq_library_jobs_active_reprocess", table_name="library_jobs")
    op.drop_index("ix_library_jobs_ready", table_name="library_jobs")
    op.drop_index("ix_library_jobs_lease", table_name="library_jobs")
    op.drop_table("library_jobs")
    op.drop_index(op.f("ix_library_import_items_task_id"), table_name="library_import_items")
    op.drop_index(op.f("ix_library_import_items_item_id"), table_name="library_import_items")
    op.drop_table("library_import_items")
    op.drop_index(op.f("ix_library_drafts_status"), table_name="library_drafts")
    op.drop_index(op.f("ix_library_drafts_sha256"), table_name="library_drafts")
    op.drop_index(op.f("ix_library_drafts_project_id"), table_name="library_drafts")
    op.drop_index(op.f("ix_library_drafts_dept_id"), table_name="library_drafts")
    op.drop_index(op.f("ix_library_drafts_batch_id"), table_name="library_drafts")
    op.drop_table("library_drafts")
    op.drop_index("ix_library_item_links_item", table_name="library_item_links")
    op.drop_index(op.f("ix_library_item_links_version_id"), table_name="library_item_links")
    op.drop_index(op.f("ix_library_item_links_document_id"), table_name="library_item_links")
    op.drop_table("library_item_links")
    op.drop_index("ix_library_events_document", table_name="library_events")
    op.drop_table("library_events")
    op.drop_index(op.f("ix_library_chunks_page"), table_name="library_chunks")
    op.drop_index("ix_library_chunks_version", table_name="library_chunks")
    op.drop_table("library_chunks")
    op.drop_index(op.f("ix_library_import_tasks_version_id"), table_name="library_import_tasks")
    op.drop_index("ix_library_import_tasks_status_created", table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_status"), table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_requested_by"), table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_project_id"), table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_document_id"), table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_dept_id"), table_name="library_import_tasks")
    op.drop_index(op.f("ix_library_import_tasks_batch_id"), table_name="library_import_tasks")
    op.drop_index("ix_library_import_tasks_batch", table_name="library_import_tasks")
    op.drop_table("library_import_tasks")
    op.drop_index("ix_ledger_worklogs_work_date", table_name="ledger_worklogs")
    op.drop_index(op.f("ix_ledger_worklogs_user_id"), table_name="ledger_worklogs")
    op.drop_index("ix_ledger_worklogs_user_date", table_name="ledger_worklogs")
    op.drop_index(op.f("ix_ledger_worklogs_project_id"), table_name="ledger_worklogs")
    op.drop_index(op.f("ix_ledger_worklogs_item_id"), table_name="ledger_worklogs")
    op.drop_index(op.f("ix_ledger_worklogs_dept_id"), table_name="ledger_worklogs")
    op.drop_table("ledger_worklogs")
    op.drop_index(op.f("ix_ledger_update_logs_occurred_at"), table_name="ledger_update_logs")
    op.drop_index(op.f("ix_ledger_update_logs_item_id"), table_name="ledger_update_logs")
    op.drop_table("ledger_update_logs")
    op.drop_index("ix_library_versions_doc_created", table_name="library_versions")
    op.drop_constraint("fk_library_documents_current_version", "library_documents", type_="foreignkey")
    op.drop_index(op.f("ix_library_versions_status"), table_name="library_versions")
    op.drop_index(op.f("ix_library_versions_sha256"), table_name="library_versions")
    op.drop_index(op.f("ix_library_versions_document_id"), table_name="library_versions")
    op.drop_table("library_versions")
    op.drop_table("ledger_item_tags")
    op.drop_index(op.f("ix_ledger_attachments_item_id"), table_name="ledger_attachments")
    op.drop_table("ledger_attachments")
    op.drop_index(op.f("ix_library_documents_uploader_id"), table_name="library_documents")
    op.drop_index(op.f("ix_library_documents_status"), table_name="library_documents")
    op.drop_index(op.f("ix_library_documents_project_id"), table_name="library_documents")
    op.drop_index(op.f("ix_library_documents_dept_id"), table_name="library_documents")
    op.drop_index(op.f("ix_library_documents_deleted_at"), table_name="library_documents")
    op.drop_table("library_documents")
    op.drop_index(op.f("ix_ledger_items_type"), table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_status"), table_name="ledger_items")
    op.drop_index("ix_ledger_items_project_status", table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_project_id"), table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_priority"), table_name="ledger_items")
    op.drop_index("ix_ledger_items_last_activity", table_name="ledger_items")
    op.drop_index("ix_ledger_items_due_date", table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_dept_id"), table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_deleted_at"), table_name="ledger_items")
    op.drop_index("ix_ledger_items_assignee_status", table_name="ledger_items")
    op.drop_index(op.f("ix_ledger_items_assignee_id"), table_name="ledger_items")
    op.drop_table("ledger_items")
    op.drop_table("sys_user_role")
    op.drop_index(op.f("ix_ledger_projects_name"), table_name="ledger_projects")
    op.drop_index(op.f("ix_ledger_projects_dept_id"), table_name="ledger_projects")
    op.drop_table("ledger_projects")
    op.drop_index(op.f("ix_ai_call_logs_user_id"), table_name="ai_call_logs")
    op.drop_index(op.f("ix_ai_call_logs_usage_scene"), table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_upstream_request_id", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_success_created", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_requested_model_created", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_request_attempt", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_provider_created", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_model_created", table_name="ai_call_logs")
    op.drop_index("ix_ai_call_logs_created_at", table_name="ai_call_logs")
    op.drop_index(op.f("ix_ai_call_logs_call_type"), table_name="ai_call_logs")
    op.drop_table("ai_call_logs")
    op.drop_table("ai_settings")
    op.drop_index(op.f("ix_sys_user_username"), table_name="sys_user")
    op.drop_index(op.f("ix_sys_user_dept_id"), table_name="sys_user")
    op.drop_table("sys_user")
    op.drop_table("sys_role_menu")
    op.drop_table("sys_role_dept")
    op.drop_index(op.f("ix_ledger_tags_name"), table_name="ledger_tags")
    op.drop_table("ledger_tags")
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
        "uq_ai_providers_role_fallback", table_name="ai_providers", postgresql_where=sa.text("role = 'fallback'")
    )
    op.drop_index("uq_ai_providers_role_default", table_name="ai_providers", postgresql_where=sa.text("role = 'default'"))
    op.drop_index(op.f("ix_ai_providers_role"), table_name="ai_providers")
    op.drop_index(op.f("ix_ai_providers_name"), table_name="ai_providers")
    op.drop_index(op.f("ix_ai_providers_is_active"), table_name="ai_providers")
    op.drop_table("ai_providers")
    # ### end Alembic commands ###
