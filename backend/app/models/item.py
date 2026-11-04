"""记录（需求 / 整改问题 / 待跟进）。

全系统只有这一张主表，用 type 区分类型，这是 docs/design.md 的核心决定。
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow
from app.models.enums import ItemStatus, ItemType, Priority

item_tags = Table(
    "ledger_item_tags",
    Base.metadata,
    Column("item_id", ForeignKey("ledger_items.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("ledger_tags.id", ondelete="CASCADE"), primary_key=True),
)


class Item(Base, TimestampMixin):
    __tablename__ = "ledger_items"
    __table_args__ = (
        Index("ix_ledger_items_project_status", "project_id", "status"),
        Index("ix_ledger_items_assignee_status", "assignee_id", "status"),
        Index("ix_ledger_items_due_date", "due_date"),
        Index("ix_ledger_items_last_activity", "last_activity_at"),
        Index(
            "ix_ledger_items_title_trgm",
            "title",
            postgresql_using="gin",
            postgresql_ops={"title": "gin_trgm_ops"},
        ),
        Index(
            "ix_ledger_items_description_trgm",
            "description",
            postgresql_using="gin",
            postgresql_ops={"description": "gin_trgm_ops"},
        ),
        Index(
            "ix_ledger_items_raw_text_trgm",
            "raw_text",
            postgresql_using="gin",
            postgresql_ops={"raw_text": "gin_trgm_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(16), default=ItemType.REQUIREMENT, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    # 来源与原文 —— AI 解析的原料，见 docs/design.md 第九节
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True)
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )

    status: Mapped[str] = mapped_column(String(24), default=ItemStatus.PENDING, nullable=False, index=True)
    priority: Mapped[str] = mapped_column(String(8), default=Priority.MEDIUM, nullable=False, index=True)

    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # 估点（计划人天）。从需求文档 / 工作量评估表里带出来的，和实际报工对账用。
    estimated_days: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)

    # 外部系统编号，为后期工具对接预留
    external_ref: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)

    # AI 解析出的附加信息（置信度、命中关键词等）
    ai_meta: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    last_activity_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    project = relationship("Project", back_populates="items", lazy="joined")
    dept = relationship("Dept", lazy="joined")
    reporter = relationship("User", foreign_keys=[reporter_id], lazy="joined")
    assignee = relationship("User", foreign_keys=[assignee_id], lazy="joined")
    tags = relationship("Tag", secondary=item_tags, lazy="selectin")
    logs = relationship(
        "UpdateLog",
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="UpdateLog.occurred_at.desc()",
    )
    attachments = relationship("Attachment", back_populates="item", cascade="all, delete-orphan", passive_deletes=True)
    library_links = relationship(
        "LibraryItemLink",
        back_populates="item",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    worklogs = relationship(
        "Worklog",
        back_populates="item",
        passive_deletes=True,
        order_by="Worklog.work_date.desc()",
    )

    @property
    def code(self) -> str:
        """对外展示编号，如 TH-128。"""
        return f"TH-{self.id}"

    @property
    def dept_name(self) -> str | None:
        return self.dept.dept_name if self.dept else None

    @property
    def actual_days(self) -> float:
        """已报工的人天合计。只在详情里用，列表不要碰这个属性，会触发懒加载。"""
        total = sum((log.days for log in self.worklogs), Decimal("0"))
        return float(round(total, 2))

    @property
    def worklog_count(self) -> int:
        return len(self.worklogs)

    @property
    def is_closed(self) -> bool:
        from app.models.enums import CLOSED_STATUSES

        return self.status in CLOSED_STATUSES
