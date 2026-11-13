"""运维档案模块。

Revision ID: 0002
Revises: 0001
Create Date: 2026-11-12 21:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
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
    op.create_table(
        "ops_units",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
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
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["requester_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewer_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["ops_units.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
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
        sa.Column("unit_code_snapshot", sa.String(length=64), nullable=False),
        sa.Column("unit_name_snapshot", sa.String(length=255), nullable=False),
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

    _seed_ops_menus()


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        """
        UPDATE sys_menu SET order_num = 5
        WHERE path = '/summary'
        """
    )
    op.execute(
        """
        UPDATE sys_menu SET order_num = 6
        WHERE path = '/system'
        """
    )
    op.execute(
        """
        DELETE FROM sys_role_menu
        WHERE menu_id IN (
            SELECT id FROM sys_menu
            WHERE perms LIKE 'ops:%'
               OR route_name = 'ops_units'
               OR path = '/ops'
        )
        """
    )
    op.execute(
        """
        DELETE FROM sys_menu
        WHERE perms LIKE 'ops:%'
           OR route_name = 'ops_units'
           OR path = '/ops'
        """
    )
    op.drop_index(op.f("ix_ops_purge_records_unit_id_snapshot"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_purged_at"), table_name="ops_purge_records")
    op.drop_index(op.f("ix_ops_purge_records_certificate_no"), table_name="ops_purge_records")
    op.drop_table("ops_purge_records")
    op.drop_index("uq_ops_delete_requests_pending_unit", table_name="ops_delete_requests")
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
