"""运维档案彻底删除凭证。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, utcnow


class OpsPurgeRecord(Base, TimestampMixin):
    """业务数据删除后仍保留的最小追责凭证。"""

    __tablename__ = "ops_purge_records"

    id: Mapped[int] = mapped_column(primary_key=True)
    certificate_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    unit_id_snapshot: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    unit_code_snapshot: Mapped[str | None] = mapped_column(String(64), nullable=True)
    unit_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    # 单位被物理删除后无法再关联查询，归属快照用于继续按部门/本人范围裁剪凭证。
    unit_dept_id_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    unit_owner_id_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    unit_created_by_id_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    request_id_snapshot: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requester_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    requester_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    requested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_self_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    purged_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    purged_by_name: Mapped[str] = mapped_column(String(128), nullable=False)
    purged_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    server_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deployment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    database_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    attachment_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    change_log_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pending_storage_keys: Mapped[list[str]] = mapped_column(
        JSONB, server_default=text("'[]'::jsonb"), nullable=False
    )
