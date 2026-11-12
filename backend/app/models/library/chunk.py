"""资料库文本块与向量。"""

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.library_policy import EMBEDDING_DIMENSIONS
from app.db.base import Base
from app.models.types import VectorType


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
