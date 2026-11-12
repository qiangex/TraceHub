"""工时（人天）报工。

单位是**人天**，不是小时 —— 需求文档、问题记录、工作量评估表里一律按天给量
（`【4天】`、`（0.5天）`、`工作量（人天）`），所以系统只存人天，支持 0.5 这样的半日。

为什么是独立表而不是记录上的一个字段：同一件事会跨月、分批上报，
上报又必须能按月份落账，所以每次报工都要能落到具体日期上。
工时也可以不关联记录，直接填写工作内容，适配只做个人工时统计的场景。
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import WorklogKind


class Worklog(Base, TimestampMixin):
    """一次按人天记录的工时投入，可关联记录和项目。"""
    __tablename__ = "ledger_worklogs"
    __table_args__ = (
        Index("ix_ledger_worklogs_user_date", "user_id", "work_date"),
        Index("ix_ledger_worklogs_work_date", "work_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_items.id", ondelete="SET NULL"), nullable=True, index=True
    )
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )

    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    # 人天，精度到 0.5（半日）
    days: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), default=WorklogKind.ACTUAL, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str] = mapped_column(String(255), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    item = relationship("Item", back_populates="worklogs")
    project = relationship("Project", lazy="joined")
    dept = relationship("Dept", lazy="joined")
    user = relationship("User", lazy="joined")

    @property
    def item_code(self) -> str:
        """连带把记录编号带出来，省得前端为一行报工再查一次记录。"""
        return self.item.code if self.item else ""

    @property
    def item_title(self) -> str:
        """关联记录标题。"""
        return self.item.title if self.item else ""

    @property
    def project_name(self) -> str | None:
        """所属项目名称。"""
        return self.project.name if self.project else None

    @property
    def dept_name(self) -> str | None:
        """所属部门名称。"""
        return self.dept.dept_name if self.dept else None
