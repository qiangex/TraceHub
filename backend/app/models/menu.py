"""菜单与按钮权限。"""

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Menu(Base, TimestampMixin):
    """菜单权限树，包含目录、页面和按钮权限。"""

    __tablename__ = "sys_menu"

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_menu.id", ondelete="SET NULL"), nullable=True, index=True
    )
    menu_name: Mapped[str] = mapped_column(String(64), nullable=False)
    order_num: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    path: Mapped[str | None] = mapped_column(String(200), nullable=True)
    route_name: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True, index=True)
    component: Mapped[str | None] = mapped_column(String(255), nullable=True)
    query_param: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_frame: Mapped[str] = mapped_column(String(1), default="N", nullable=False)
    is_cache: Mapped[str] = mapped_column(String(1), default="Y", nullable=False)
    menu_type: Mapped[str] = mapped_column(String(1), nullable=False, index=True)
    visible: Mapped[str] = mapped_column(String(1), default="0", nullable=False)
    status: Mapped[str] = mapped_column(String(1), default="0", nullable=False, index=True)
    perms: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    icon: Mapped[str | None] = mapped_column(String(100), nullable=True)
    active_menu: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_builtin: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
