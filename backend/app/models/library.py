"""资料库：逻辑资料、文件版本、处理任务和记录依据关联。"""

import json
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import UserDefinedType

from app.core.library_policy import EMBEDDING_DIMENSIONS
from app.db.base import Base, TimestampMixin, utcnow


class VectorType(UserDefinedType):
    """只声明 pgvector 类型，避免把向量当成 JSON 在 Python 侧全量读出来。"""

    cache_ok = True

    def __init__(self, dimensions: int):
        self.dimensions = dimensions

    def get_col_spec(self, **_: object) -> str:
        return f"vector({self.dimensions})"

    def bind_processor(self, dialect):
        del dialect
        return lambda value: json.dumps(value) if value is not None else None

    def result_processor(self, dialect, coltype):
        del dialect, coltype

        def process(value: object) -> list[float] | None:
            if value is None:
                return None
            if isinstance(value, list):
                return [float(item) for item in value]
            return [float(item) for item in str(value).strip("[]").split(",") if item.strip()]

        return process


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
        return self.project.name if self.project else None

    @property
    def version_count(self) -> int:
        return len(self.versions)

    @property
    def link_count(self) -> int:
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
        return len(self.links)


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


class LibraryChunk(Base):
    """可用于关键词或语义检索的文本块，定位信息随版本固定。"""

    __tablename__ = "library_chunks"
    __table_args__ = (
        UniqueConstraint("version_id", "seq", name="uq_library_chunk_seq"),
        Index("ix_library_chunks_version", "version_id"),
        Index(
            "ix_library_chunks_content_trgm",
            "content",
            postgresql_using="gin",
            postgresql_ops={"content": "gin_trgm_ops"},
        ),
        Index(
            "ix_library_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    version_id: Mapped[int] = mapped_column(
        ForeignKey("library_versions.id", ondelete="CASCADE"), nullable=False
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    locator: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    sheet_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    row_from: Mapped[int | None] = mapped_column(Integer, nullable=True)
    row_to: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_used: Mapped[bool] = mapped_column(default=False, nullable=False)
    embedding_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    embedding: Mapped[list[float] | None] = mapped_column(VectorType(EMBEDDING_DIMENSIONS), nullable=True)

    version = relationship("LibraryVersion", back_populates="chunks")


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


class LibraryJob(Base, TimestampMixin):
    """PostgreSQL 任务队列；SKIP LOCKED 领取，租约超时后可重新处理。"""

    __tablename__ = "library_jobs"
    __table_args__ = (
        Index("ix_library_jobs_ready", "status", "available_at"),
        Index("ix_library_jobs_lease", "status", "lease_until"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="queued", nullable=False)
    draft_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_drafts.id", ondelete="CASCADE"), nullable=True, index=True
    )
    version_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_versions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    available_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    locked_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)


class LibraryEvent(Base):
    """资料库审计流水，记录自动归并、拆分、删除和重新索引等动作。"""

    __tablename__ = "library_events"
    __table_args__ = (Index("ix_library_events_document", "document_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("library_documents.id", ondelete="CASCADE"), nullable=False
    )
    version_id: Mapped[int | None] = mapped_column(
        ForeignKey("library_versions.id", ondelete="SET NULL"), nullable=True
    )
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    meta: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    actor = relationship("User", lazy="joined")
    version = relationship("LibraryVersion", lazy="joined")
    document = relationship("LibraryDocument", back_populates="events")
