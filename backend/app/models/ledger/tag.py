"""标签。"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Tag(Base, TimestampMixin):
    __tablename__ = "ledger_tags"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    color: Mapped[str] = mapped_column(String(16), default="#409EFF", nullable=False)
