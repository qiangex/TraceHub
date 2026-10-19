"""部门。"""

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Dept(Base, TimestampMixin):
    """树形组织部门。"""

    __tablename__ = "sys_dept"

    id: Mapped[int] = mapped_column(primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ancestors: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    dept_name: Mapped[str] = mapped_column(String(64), nullable=False)
    order_num: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    # 负责人只保存用户 ID，避免与用户表形成循环外键。
    leader_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(1), default="0", nullable=False, index=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)

    users = relationship("User", back_populates="dept", foreign_keys="User.dept_id")
