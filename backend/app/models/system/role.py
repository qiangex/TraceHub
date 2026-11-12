"""角色与 RBAC 关联表。"""

from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import RoleDataScope

user_roles = Table(
    "sys_user_role",
    Base.metadata,
    Column("user_id", ForeignKey("sys_user.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", ForeignKey("sys_role.id", ondelete="CASCADE"), primary_key=True),
)

role_menus = Table(
    "sys_role_menu",
    Base.metadata,
    Column("role_id", ForeignKey("sys_role.id", ondelete="CASCADE"), primary_key=True),
    Column("menu_id", ForeignKey("sys_menu.id", ondelete="CASCADE"), primary_key=True),
)

role_depts = Table(
    "sys_role_dept",
    Base.metadata,
    Column("role_id", ForeignKey("sys_role.id", ondelete="CASCADE"), primary_key=True),
    Column("dept_id", ForeignKey("sys_dept.id", ondelete="CASCADE"), primary_key=True),
)


class Role(Base, TimestampMixin):
    """角色及其菜单、部门权限关联。"""

    __tablename__ = "sys_role"

    id: Mapped[int] = mapped_column(primary_key=True)
    role_name: Mapped[str] = mapped_column(String(64), nullable=False)
    role_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    role_sort: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    data_scope: Mapped[str] = mapped_column(String(1), default=RoleDataScope.ALL, nullable=False)
    menu_check_strictly: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    dept_check_strictly: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(1), default="0", nullable=False, index=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)

    # 菜单和自定义数据范围只在角色详情、授权校验时使用，不在所有角色查询里连带加载。
    menus = relationship("Menu", secondary=role_menus, lazy="select")
    depts = relationship("Dept", secondary=role_depts, lazy="select")
