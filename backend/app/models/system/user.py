"""用户。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.system.role import user_roles


class User(Base, TimestampMixin):
    """系统账号，通过角色获得菜单、按钮和数据范围权限。"""
    __tablename__ = "sys_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    dept_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="SET NULL"), nullable=True, index=True
    )
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    job_title: Mapped[str | None] = mapped_column(String(64), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    login_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)

    dept = relationship("Dept", back_populates="users", foreign_keys=[dept_id], lazy="joined")
    # 角色只在鉴权和用户管理里需要，列表里的负责人/项目 owner 不应连带加载角色权限树。
    roles = relationship("Role", secondary=user_roles, lazy="select")

    @property
    def dept_name(self) -> str | None:
        """所属部门名称。"""
        return self.dept.dept_name if self.dept else None
