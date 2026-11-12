"""附件（截图、文档、日志）。"""

from sqlalchemy import BigInteger, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Attachment(Base, TimestampMixin):
    """记录附件；文件内容存对象存储，这里只保存元数据和对象键。"""
    __tablename__ = "ledger_attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(
        ForeignKey("ledger_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploader_id: Mapped[int | None] = mapped_column(ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    item = relationship("Item", back_populates="attachments")
    uploader = relationship("User", lazy="joined")
