"""锁定单位删除申请。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow


class OpsDeleteRequest(Base, TimestampMixin):
    """创建人提交、管理员审批的删除申请。"""

    __tablename__ = "ops_delete_requests"
    __table_args__ = (
        Index(
            "uq_ops_delete_requests_pending_unit",
            "unit_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
        Index(
            "ix_ops_delete_requests_requester_notice",
            "requester_id",
            "status",
            "requester_read_at",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(
        ForeignKey("ops_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requester_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    requester_name: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    reviewer_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    requester_read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_self_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)

    unit = relationship("OpsUnit", back_populates="delete_requests", lazy="select")
    requester = relationship("User", foreign_keys=[requester_id], lazy="joined")
    reviewer = relationship("User", foreign_keys=[reviewer_id], lazy="joined")

    @property
    def unit_code(self) -> str | None:
        """删除申请列表需要的单位编码快照，不额外暴露完整单位。"""
        return self.unit.code if self.unit else None

    @property
    def unit_name(self) -> str | None:
        """删除申请列表需要的单位名称。"""
        return self.unit.name if self.unit else None
