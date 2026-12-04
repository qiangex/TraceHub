"""资料库文件版本。"""

from sqlalchemy import BigInteger, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LibraryVersion(Base, TimestampMixin):
    """资料的一个不可变文件版本。"""

    __tablename__ = "library_versions"
    __table_args__ = (
        UniqueConstraint("document_id", "version_no", name="uq_library_version_no"),
        Index("ix_library_versions_doc_created", "document_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("library_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    preview_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    searchable_pdf_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sheet_preview_key: Mapped[str | None] = mapped_column(String(512), nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    extension: Mapped[str] = mapped_column(String(24), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="processing", nullable=False, index=True)
    preview_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    ocr_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    index_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    match_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    match_reason: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    version_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    uploaded_by: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )

    document = relationship(
        "LibraryDocument",
        back_populates="versions",
        foreign_keys=[document_id],
    )
    uploader = relationship("User", lazy="joined")
    chunks = relationship(
        "LibraryChunk",
        back_populates="version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="LibraryChunk.seq",
    )
    links = relationship(
        "LibraryItemLink",
        back_populates="version",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def link_count(self) -> int:
        """关联记录数。"""
        return len(self.links)
