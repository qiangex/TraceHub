"""系统管理表与 RBAC

系统管理表统一使用 sys_ 前缀，用户与角色只通过关联表维护。

Revision ID: 0006
Revises: 0003
Create Date: 2026-10-19 22:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0006"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """升级表结构。"""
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
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "role_id"),
    )

    op.add_column("users", sa.Column("dept_id", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("phone_number", sa.String(length=32), nullable=True))
    op.add_column("users", sa.Column("job_title", sa.String(length=64), nullable=True))
    op.add_column("users", sa.Column("login_date", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("remark", sa.Text(), nullable=True))
    op.create_index(op.f("ix_users_dept_id"), "users", ["dept_id"], unique=False)
    op.create_foreign_key(
        "fk_users_dept_id_sys_dept",
        "users",
        "sys_dept",
        ["dept_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.rename_table("users", "sys_user")
    op.execute('ALTER INDEX "ix_users_username" RENAME TO "ix_sys_user_username"')
    op.execute('ALTER INDEX "ix_users_dept_id" RENAME TO "ix_sys_user_dept_id"')
    op.execute('ALTER TABLE "sys_user" RENAME CONSTRAINT "users_pkey" TO "sys_user_pkey"')
    op.execute('ALTER TABLE "sys_user" RENAME CONSTRAINT "users_email_key" TO "sys_user_email_key"')
    op.execute(
        'ALTER TABLE "sys_user" RENAME CONSTRAINT "fk_users_dept_id_sys_dept" TO "fk_sys_user_dept_id_sys_dept"'
    )
    op.execute('ALTER SEQUENCE "users_id_seq" RENAME TO "sys_user_id_seq"')
    op.drop_column("sys_user", "role")

    _seed_rbac()


def downgrade() -> None:
    """回退表结构。"""
    op.add_column(
        "sys_user",
        sa.Column("role", sa.String(length=16), nullable=False, server_default="member"),
    )
    op.execute(
        """
        UPDATE sys_user AS users
        SET role = CASE
            WHEN EXISTS (
                SELECT 1
                FROM sys_user_role AS user_role
                JOIN sys_role AS roles ON roles.id = user_role.role_id
                WHERE user_role.user_id = users.id
                  AND roles.role_key = 'admin'
                  AND roles.status = '0'
            ) THEN 'admin'
            WHEN EXISTS (
                SELECT 1
                FROM sys_user_role AS user_role
                JOIN sys_role AS roles ON roles.id = user_role.role_id
                WHERE user_role.user_id = users.id
                  AND roles.role_key = 'viewer'
                  AND roles.status = '0'
            ) THEN 'viewer'
            ELSE 'member'
        END
        """
    )
    op.alter_column("sys_user", "role", existing_type=sa.String(length=16), server_default=None)

    op.drop_table("sys_user_role")
    op.drop_table("sys_role_menu")
    op.drop_table("sys_role_dept")
    op.drop_index(op.f("ix_sys_role_status"), table_name="sys_role")
    op.drop_index(op.f("ix_sys_role_role_key"), table_name="sys_role")
    op.drop_table("sys_role")
    op.drop_index(op.f("ix_sys_menu_status"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_route_name"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_perms"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_parent_id"), table_name="sys_menu")
    op.drop_index(op.f("ix_sys_menu_menu_type"), table_name="sys_menu")
    op.drop_table("sys_menu")

    op.drop_constraint("fk_sys_user_dept_id_sys_dept", "sys_user", type_="foreignkey")
    op.drop_index(op.f("ix_sys_user_dept_id"), table_name="sys_user")
    op.drop_column("sys_user", "remark")
    op.drop_column("sys_user", "login_date")
    op.drop_column("sys_user", "job_title")
    op.drop_column("sys_user", "phone_number")
    op.drop_column("sys_user", "dept_id")

    op.execute('ALTER SEQUENCE "sys_user_id_seq" RENAME TO "users_id_seq"')
    op.execute('ALTER TABLE "sys_user" RENAME CONSTRAINT "sys_user_email_key" TO "users_email_key"')
    op.execute('ALTER TABLE "sys_user" RENAME CONSTRAINT "sys_user_pkey" TO "users_pkey"')
    op.execute('ALTER INDEX "ix_sys_user_username" RENAME TO "ix_users_username"')
    op.rename_table("sys_user", "users")

    op.drop_index(op.f("ix_sys_dept_status"), table_name="sys_dept")
    op.drop_index(op.f("ix_sys_dept_parent_id"), table_name="sys_dept")
    op.drop_table("sys_dept")


def _seed_rbac() -> None:
    """写入根部门、内置角色与系统菜单。"""
    bind = op.get_bind()
    root_dept_id = bind.execute(
        sa.text(
            """
            INSERT INTO sys_dept (parent_id, ancestors, dept_name, order_num, status, remark)
            VALUES (NULL, '0', 'TraceHub', 0, '0', '系统根部门')
            RETURNING id
            """
        )
    ).scalar_one()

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
    all_menu_ids = list(menu_ids.values())
    for role_key, assigned_ids in (
        ("admin", all_menu_ids),
        ("member", [menu_ids[key] for key in regular_menu_keys]),
        ("viewer", [menu_ids[key] for key in regular_menu_keys]),
    ):
        for menu_id in assigned_ids:
            bind.execute(
                sa.text("INSERT INTO sys_role_menu (role_id, menu_id) VALUES (:role_id, :menu_id)"),
                {"role_id": role_ids[role_key], "menu_id": menu_id},
            )

    bind.execute(
        sa.text("UPDATE sys_user SET dept_id = :dept_id WHERE dept_id IS NULL"),
        {"dept_id": root_dept_id},
    )
