"""资料库导入台账任务：持久化解析草稿、进度、失败原因和生成记录。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

IMPORT_TASK_STATUS_LABELS = {
    "queued": "排队中",
    "parsing": "解析中",
    "awaiting_confirmation": "待核对",
    "committing": "生成记录中",
    "completed": "已完成",
    "failed": "失败",
}


class LibraryImportTask(Base, TimestampMixin):
    """一次「从资料版本导入台账」的完整任务记录。"""

    __tablename__ = "library_import_tasks"
    __table_args__ = (
        Index("ix_library_import_tasks_batch", "batch_id", "created_at"),
        Index("ix_library_import_tasks_status_created", "status", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)

    # 资料和版本可能因归并、回收或彻底删除变化；标题、版本号和文件名做快照，
    # 保证任务历史始终可读。
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_documents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    version_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_versions.id", ondelete="SET NULL"), nullable=True, index=True
    )
    document_title: Mapped[str] = mapped_column(String(255), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    status: Mapped[str] = mapped_column(String(32), default="queued", nullable=False, index=True)
    mode: Mapped[str] = mapped_column(String(16), default="auto", nullable=False)
    parse_source: Mapped[str | None] = mapped_column(String(16), nullable=True)
    create_worklogs: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )

    entry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    worklog_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attachment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warnings: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    draft: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    commit_attempt: Mapped[str | None] = mapped_column(String(32), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    project = relationship("Project", lazy="joined")
    assignee = relationship("User", foreign_keys=[assignee_id], lazy="joined")
    requester = relationship("User", foreign_keys=[requested_by], lazy="joined")
    generated_items = relationship(
        "LibraryImportItem",
        back_populates="task",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="LibraryImportItem.id",
    )

    @property
    def display_status(self) -> str:
        """对外展示的处理状态。"""
        return IMPORT_TASK_STATUS_LABELS.get(self.status, self.status)

    @property
    def warning_count(self) -> int:
        """告警数量。"""
        return len(self.warnings or [])


class LibraryImportItem(Base):
    """任务生成的记录快照；记录被彻底删除后仍保留任务历史。"""

    __tablename__ = "library_import_items"
    __table_args__ = (UniqueConstraint("task_id", "item_id", name="uq_library_import_item"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("library_import_tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_items.id", ondelete="SET NULL"), nullable=True, index=True
    )
    item_code: Mapped[str] = mapped_column(String(32), nullable=False)
    item_title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    task = relationship("LibraryImportTask", back_populates="generated_items")
