"""资料库逻辑资料。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LibraryDocument(Base, TimestampMixin):
    """一份逻辑资料；版本文件单独保存，资料标题可以独立修改。"""

    __tablename__ = "library_documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    category: Mapped[str] = mapped_column(String(32), default="other", nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploader_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )
    current_version_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "library_versions.id",
            name="fk_library_documents_current_version",
            ondelete="SET NULL",
            use_alter=True,
        ),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    project = relationship("Project", lazy="joined")
    dept = relationship("Dept", lazy="joined")
    uploader = relationship("User", lazy="joined")
    current_version = relationship(
        "LibraryVersion",
        foreign_keys=[current_version_id],
        post_update=True,
        lazy="joined",
    )
    versions = relationship(
        "LibraryVersion",
        back_populates="document",
        foreign_keys="LibraryVersion.document_id",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="LibraryVersion.version_no.desc()",
    )
    links = relationship(
        "LibraryItemLink",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    events = relationship(
        "LibraryEvent",
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="LibraryEvent.created_at.desc()",
    )

    @property
    def project_name(self) -> str | None:
        """所属项目名称。"""
        return self.project.name if self.project else None

    @property
    def version_count(self) -> int:
        """版本数量。"""
        return len(self.versions)

    @property
    def link_count(self) -> int:
        """关联记录数。"""
        return len(self.links)

    @property
    def import_status(self) -> str:
        """当前版本是否已经发起或完成导入；列表服务可覆盖为批量查询结果。"""
        override = getattr(self, "_import_status", None)
        if override:
            return str(override)
        if self.current_version is None:
            return "unavailable"
        if self.current_version.status == "processing":
            return "processing"
        if self.current_version.status != "ready":
            return "unavailable"
        return "ready"
