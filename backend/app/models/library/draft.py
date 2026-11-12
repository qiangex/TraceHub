"""资料库上传暂存。"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LibraryDraft(Base, TimestampMixin):
    """上传暂存区：处理完成并判断版本关系后才正式归入资料。"""

    __tablename__ = "library_drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("ledger_projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    uploader_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    extension: Mapped[str] = mapped_column(String(24), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="other", nullable=False)
    version_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    chunks: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    preview_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    searchable_pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="processing", nullable=False, index=True)
    candidate_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_documents.id", ondelete="SET NULL"), nullable=True
    )
    resolved_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_documents.id", ondelete="SET NULL"), nullable=True
    )
    resolved_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_versions.id", ondelete="SET NULL"), nullable=True
    )
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_reason: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    project = relationship("Project", lazy="joined")
    uploader = relationship("User", lazy="joined")
    candidate_document = relationship("LibraryDocument", foreign_keys=[candidate_document_id], lazy="joined")
    resolved_document = relationship("LibraryDocument", foreign_keys=[resolved_document_id], lazy="joined")
    resolved_version = relationship("LibraryVersion", foreign_keys=[resolved_version_id], lazy="joined")
