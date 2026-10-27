"""代码提交事实与台账关联。"""

from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

code_commit_items = Table(
    "code_commit_items",
    Base.metadata,
    Column("commit_id", ForeignKey("code_commits.id", ondelete="CASCADE"), primary_key=True),
    Column("item_id", ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
)


class CodeCommit(Base, TimestampMixin):
    """一次 SVN revision 的规范化结果。"""

    __tablename__ = "code_commits"
    __table_args__ = (
        UniqueConstraint("repository_id", "revision", name="uq_code_commits_repository_revision"),
        Index("ix_code_commits_committed_at", "committed_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("code_repositories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision: Mapped[int] = mapped_column(BigInteger, nullable=False)
    author_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    committed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False, default="")
    changed_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    added_lines: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deleted_lines: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    binary_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    changed_paths: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    stats_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    repository = relationship("CodeRepository", back_populates="commits", lazy="joined")
    items = relationship("Item", secondary=code_commit_items, lazy="selectin")

    @property
    def repository_name(self) -> str:
        return self.repository.name if self.repository else ""

    @property
    def revision_label(self) -> str:
        return f"r{self.revision}"
