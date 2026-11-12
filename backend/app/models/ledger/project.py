"""项目。"""

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Project(Base, TimestampMixin):
    """业务项目，用于归集记录、资料和工时。"""
    __tablename__ = "ledger_projects"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    dept = relationship("Dept", lazy="joined")
    owner = relationship("User", lazy="joined")
    items = relationship("Item", back_populates="project", passive_deletes=True)

    @property
    def dept_name(self) -> str | None:
        """所属部门名称。"""
        return self.dept.dept_name if self.dept else None
