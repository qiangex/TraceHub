"""TraceHub 初始表结构

单文件基线迁移，包含当前全部业务表、系统管理表、索引、外键和内置 RBAC 数据。
后续结构变更继续从本版本追加新迁移。

Revision ID: 0001
Revises:
Create Date: 2026-10-19 23:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """升级表结构。"""
    _create_system_tables()
    _create_business_tables()
    _seed_rbac()


def downgrade() -> None:
    """回退表结构。"""
    op.drop_table("worklogs")
    op.drop_table("update_logs")
    op.drop_table("attachments")
    op.drop_table("item_tags")
    op.drop_table("items")
    op.drop_table("projects")
    op.drop_table("sys_user_role")
    op.drop_table("sys_role_menu")
    op.drop_table("sys_role_dept")
    op.drop_table("sys_user")
    op.drop_table("sys_role")
    op.drop_table("sys_menu")
    op.drop_table("sys_dept")
    op.drop_table("tags")


def _create_system_tables() -> None:
    """创建用户、部门、角色和菜单表。"""
    op.create_table(
        "sys_dept",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("ancestors", sa.String(length=500), nullable=False),
        sa.Column("dept_name", sa.String(length=64), nullable=False),
        sa.Column("order_num", sa.Integer(), nullable=False),
        sa.Column("leader_id", sa.Integer(), nullable=True),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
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
        sa.Column("is_frame", sa.String(length=1), nullable=False),
        sa.Column("is_cache", sa.String(length=1), nullable=False),
        sa.Column("menu_type", sa.String(length=1), nullable=False),
        sa.Column("visible", sa.String(length=1), nullable=False),
        sa.Column("status", sa.String(length=1), nullable=False),
        sa.Column("perms", sa.String(length=100), nullable=True),
        sa.Column("icon", sa.String(length=100), nullable=True),
        sa.Column("active_menu", sa.String(length=255), nullable=True),
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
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
        sa.Column("is_builtin", sa.Boolean(), nullable=False),
        sa.Column("remark", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sys_role_role_key"), "sys_role", ["role_key"], unique=True)
    op.create_index(op.f("ix_sys_role_status"), "sys_role", ["status"], unique=False)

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
        "sys_user_role",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["sys_role.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )


def _create_business_tables() -> None:
    """创建业务表。"""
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
        "projects",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_projects_name"), "projects", ["name"], unique=True)

    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("project_id", sa.Integer(), nullable=True),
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
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reporter_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_items_assignee_id"), "items", ["assignee_id"], unique=False)
    op.create_index("ix_items_assignee_status", "items", ["assignee_id", "status"], unique=False)
    op.create_index(op.f("ix_items_deleted_at"), "items", ["deleted_at"], unique=False)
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
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("days", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("content", sa.String(length=255), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_worklogs_item_id"), "worklogs", ["item_id"], unique=False)
    op.create_index(op.f("ix_worklogs_project_id"), "worklogs", ["project_id"], unique=False)
    op.create_index(op.f("ix_worklogs_user_id"), "worklogs", ["user_id"], unique=False)
    op.create_index("ix_worklogs_user_date", "worklogs", ["user_id", "work_date"], unique=False)
    op.create_index("ix_worklogs_work_date", "worklogs", ["work_date"], unique=False)


def _seed_rbac() -> None:
    """写入根部门、内置角色与系统菜单。"""
    bind = op.get_bind()
    bind.execute(
        sa.text(
            """
            INSERT INTO sys_dept (parent_id, ancestors, dept_name, order_num, status, remark)
            VALUES (NULL, '0', 'TraceHub', 0, '0', '系统根部门')
            """
        )
    )

    role_rows = [
        ("超级管理员", "admin", 1, "1", True, "拥有全部管理权限"),
        ("成员", "member", 2, "1", True, "可维护日常业务数据"),
        ("只读成员", "viewer", 3, "1", True, "只能查看数据"),
    ]
    role_ids: dict[str, int] = {}
    for role_name, role_key, role_sort, data_scope, is_builtin, remark in role_rows:
        role_ids[role_key] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_role (
                    role_name, role_key, role_sort, data_scope,
                    menu_check_strictly, dept_check_strictly, status, is_builtin, remark
                )
                VALUES (:role_name, :role_key, :role_sort, :data_scope, true, true, '0', :is_builtin, :remark)
                RETURNING id
                """
            ),
            {
                "role_name": role_name,
                "role_key": role_key,
                "role_sort": role_sort,
                "data_scope": data_scope,
                "is_builtin": is_builtin,
                "remark": remark,
            },
        ).scalar_one()

    menu_rows = [
        ("inbox", None, "待办中心", 1, "/inbox", "inbox", "C", "mdi:clipboard-text-clock-outline", None),
        ("records", None, "记录管理", 2, "/records", None, "M", "mdi:inbox-arrow-down-outline", None),
        (
            "records_projects",
            "records",
            "项目管理",
            1,
            "/records/projects",
            "records_projects",
            "C",
            "mdi:folder-multiple-outline",
            None,
        ),
        (
            "records_ledger",
            "records",
            "记录台账",
            2,
            "/records/ledger",
            "records_ledger",
            "C",
            "mdi:format-list-bulleted-square",
            None,
        ),
        (
            "records_search",
            "records",
            "台账检索",
            3,
            "/records/search",
            "records_search",
            "C",
            "mdi:database-search-outline",
            None,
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
            None,
        ),
        ("summary", None, "报表中心", 3, "/summary", None, "M", "mdi:chart-box-outline", None),
        (
            "summary_reports",
            "summary",
            "周报汇总",
            1,
            "/summary/reports",
            "summary_reports",
            "C",
            "mdi:file-chart-outline",
            None,
        ),
        (
            "summary_worklogs",
            "summary",
            "工时统计",
            2,
            "/summary/worklogs",
            "summary_worklogs",
            "C",
            "mdi:clock-time-four-outline",
            None,
        ),
        ("settings", None, "系统管理", 4, "/settings", None, "M", "mdi:cog-outline", None),
        (
            "settings_dept",
            "settings",
            "部门管理",
            1,
            "/settings/dept",
            "settings_dept",
            "C",
            "mdi:office-building-cog-outline",
            "system:dept:list",
        ),
        (
            "settings_user",
            "settings",
            "用户管理",
            2,
            "/settings/user",
            "settings_user",
            "C",
            "mdi:account-multiple-outline",
            "system:user:list",
        ),
        (
            "settings_role",
            "settings",
            "角色管理",
            3,
            "/settings/role",
            "settings_role",
            "C",
            "mdi:shield-account-outline",
            "system:role:list",
        ),
        (
            "settings_menu",
            "settings",
            "菜单管理",
            4,
            "/settings/menu",
            "settings_menu",
            "C",
            "mdi:menu-open",
            "system:menu:list",
        ),
        (
            "settings_tag",
            "settings",
            "标签管理",
            5,
            "/settings/tag",
            "settings_tag",
            "C",
            "mdi:tag-outline",
            None,
        ),
        (
            "settings_ai",
            "settings",
            "AI 能力",
            6,
            "/settings/ai",
            "settings_ai",
            "C",
            "mdi:robot-outline",
            None,
        ),
    ]
    menu_ids: dict[str, int] = {}
    for key, parent_key, menu_name, order_num, path, route_name, menu_type, icon, perms in menu_rows:
        parent_id = menu_ids.get(parent_key) if parent_key else None
        menu_ids[key] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_menu (
                    parent_id, menu_name, order_num, path, route_name, menu_type,
                    is_frame, is_cache, visible, status, perms, icon, is_builtin, remark
                )
                VALUES (
                    :parent_id, :menu_name, :order_num, :path, :route_name, :menu_type,
                    'N', 'Y', '0', '0', :perms, :icon, true, :remark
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
                "perms": perms,
                "icon": icon,
                "remark": f"静态路由 {route_name}" if route_name else f"{menu_name}目录",
            },
        ).scalar_one()

    button_rows = [
        ("settings_user", "用户新增", "system:user:add", 1),
        ("settings_user", "用户修改", "system:user:edit", 2),
        ("settings_user", "用户删除", "system:user:remove", 3),
        ("settings_role", "角色新增", "system:role:add", 1),
        ("settings_role", "角色修改", "system:role:edit", 2),
        ("settings_role", "角色删除", "system:role:remove", 3),
        ("settings_role", "分配权限", "system:role:assign", 4),
        ("settings_menu", "菜单新增", "system:menu:add", 1),
        ("settings_menu", "菜单修改", "system:menu:edit", 2),
        ("settings_menu", "菜单删除", "system:menu:remove", 3),
        ("settings_dept", "部门新增", "system:dept:add", 1),
        ("settings_dept", "部门修改", "system:dept:edit", 2),
        ("settings_dept", "部门删除", "system:dept:remove", 3),
    ]
    for parent_key, menu_name, perms, order_num in button_rows:
        menu_ids[perms] = bind.execute(
            sa.text(
                """
                INSERT INTO sys_menu (
                    parent_id, menu_name, order_num, menu_type, is_frame, is_cache,
                    visible, status, perms, is_builtin, remark
                )
                VALUES (
                    :parent_id, :menu_name, :order_num, 'F', 'N', 'Y',
                    '0', '0', :perms, true, '按钮权限'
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

    regular_menu_keys = [
        "inbox",
        "records",
        "records_projects",
        "records_ledger",
        "records_search",
        "records_board",
        "summary",
        "summary_reports",
        "summary_worklogs",
        "settings",
        "settings_tag",
    ]
    for role_key, assigned_ids in (
        ("admin", list(menu_ids.values())),
        ("member", [menu_ids[key] for key in regular_menu_keys]),
        ("viewer", [menu_ids[key] for key in regular_menu_keys]),
    ):
        for menu_id in assigned_ids:
            bind.execute(
                sa.text("INSERT INTO sys_role_menu (role_id, menu_id) VALUES (:role_id, :menu_id)"),
                {"role_id": role_ids[role_key], "menu_id": menu_id},
            )
