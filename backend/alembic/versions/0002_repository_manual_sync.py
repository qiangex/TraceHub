"""repository manual sync

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-27 12:00:00.000000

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
    """移除旧上报方式专用的仓库标识，并给仓库接入菜单补手动拉取权限。"""
    op.drop_index(op.f("ix_code_repositories_repository_key"), table_name="code_repositories")
    op.drop_column("code_repositories", "repository_key")

    bind = op.get_bind()
    parent_id = bind.execute(
        sa.text(
            """
            SELECT id
            FROM sys_menu
            WHERE route_name = 'repositories_manage' AND menu_type = 'C'
            """
        )
    ).scalar_one()
    menu_id = bind.execute(
        sa.text(
            """
            INSERT INTO sys_menu (
                parent_id, menu_name, order_num, menu_type, is_cache,
                visible, status, perms, remark
            )
            VALUES (
                :parent_id, '手动拉取', 4, 'F', 'Y',
                '0', '0', 'repositories:sync', '按钮权限'
            )
            RETURNING id
            """
        ),
        {"parent_id": parent_id},
    ).scalar_one()
    bind.execute(
        sa.text(
            """
            INSERT INTO sys_role_menu (role_id, menu_id)
            SELECT DISTINCT role_menu.role_id, :menu_id
            FROM sys_role_menu AS role_menu
            JOIN sys_menu AS menu ON menu.id = role_menu.menu_id
            WHERE menu.perms = 'repositories:edit'
            ON CONFLICT (role_id, menu_id) DO NOTHING
            """
        ),
        {"menu_id": menu_id},
    )


def downgrade() -> None:
    """恢复旧版仓库标识列，并删除手动拉取权限。"""
    bind = op.get_bind()
    menu_id = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE perms = 'repositories:sync' AND menu_type = 'F'")
    ).scalar_one_or_none()
    if menu_id is not None:
        bind.execute(sa.text("DELETE FROM sys_role_menu WHERE menu_id = :menu_id"), {"menu_id": menu_id})
        bind.execute(sa.text("DELETE FROM sys_menu WHERE id = :menu_id"), {"menu_id": menu_id})

    op.add_column("code_repositories", sa.Column("repository_key", sa.String(length=64), nullable=True))
    op.execute("UPDATE code_repositories SET repository_key = 'repo-' || id")
    op.alter_column("code_repositories", "repository_key", nullable=False)
    op.create_index(
        op.f("ix_code_repositories_repository_key"),
        "code_repositories",
        ["repository_key"],
        unique=True,
    )
