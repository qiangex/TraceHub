"""代码仓库配置。"""

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class CodeRepository(Base, TimestampMixin):
    """一个受 TraceHub 采集的 SVN 仓库。"""

    __tablename__ = "code_repositories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(16), default="svn", nullable=False)
    svn_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    svn_username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    svn_password_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    project_id: Mapped[int | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    include_paths: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    exclude_paths: Mapped[list] = mapped_column(JSONB, default=list, nullable=False)
    last_synced_revision: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sync_status: Mapped[str] = mapped_column(
        String(16), default="idle", server_default="idle", nullable=False
    )
    sync_target_revision: Mapped[int] = mapped_column(
        BigInteger, default=0, server_default="0", nullable=False
    )
    sync_total_revisions: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    sync_processed_revisions: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    sync_imported: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sync_duplicates: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sync_linked_items: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    sync_started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sync_finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    sync_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)

    project = relationship("Project", lazy="joined")
    commits = relationship(
        "CodeCommit",
        back_populates="repository",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def project_name(self) -> str | None:
        return self.project.name if self.project else None

    @property
    def has_svn_password(self) -> bool:
        return bool(self.svn_password_encrypted)
