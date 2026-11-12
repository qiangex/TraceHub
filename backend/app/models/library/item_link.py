"""资料与台账记录的引用关系。"""

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class LibraryItemLink(Base, TimestampMixin):
    """记录与具体资料版本的引用关系。"""

    __tablename__ = "library_item_links"
    __table_args__ = (
        UniqueConstraint("version_id", "item_id", "relation_type", name="uq_library_item_link"),
        Index("ix_library_item_links_item", "item_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("library_documents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_id: Mapped[int] = mapped_column(
        ForeignKey("library_versions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    item_id: Mapped[int] = mapped_column(
        ForeignKey("ledger_items.id", ondelete="CASCADE"), nullable=False
    )
    relation_type: Mapped[str] = mapped_column(String(24), default="evidence", nullable=False)
    locator: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    quote: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )

    document = relationship("LibraryDocument", back_populates="links")
    version = relationship("LibraryVersion", back_populates="links")
    item = relationship("Item", back_populates="library_links")
    creator = relationship("User", lazy="joined")
