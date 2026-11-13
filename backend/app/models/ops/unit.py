"""被运维单位档案。"""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class OpsUnit(Base, TimestampMixin):
    """一家被运维单位及其锁定、回收站生命周期。"""

    __tablename__ = "ops_units"
    __table_args__ = (
        Index("ix_ops_units_dept_status", "dept_id", "status"),
        Index("ix_ops_units_owner_status", "owner_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    short_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    unit_type: Mapped[str] = mapped_column(String(32), default="client", nullable=False)
    industry: Mapped[str | None] = mapped_column(String(64), nullable=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="active", nullable=False, index=True)

    dept_id: Mapped[int] = mapped_column(
        ForeignKey("sys_dept.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    owner_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True, index=True
    )

    contact_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)

    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    locked_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    delete_requested_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    deleted_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    purge_after: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    dept = relationship("Dept", lazy="joined")
    owner = relationship("User", foreign_keys=[owner_id], lazy="joined")
    creator = relationship("User", foreign_keys=[created_by_id], lazy="select")
    locker = relationship("User", foreign_keys=[locked_by_id], lazy="select")
    deleter = relationship("User", foreign_keys=[deleted_by_id], lazy="select")
    servers = relationship(
        "OpsServer",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    deployments = relationship(
        "OpsDeployment",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    databases = relationship(
        "OpsDatabase",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    attachments = relationship(
        "OpsAttachment",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    change_logs = relationship(
        "OpsChangeLog",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    delete_requests = relationship(
        "OpsDeleteRequest",
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
        order_by="OpsDeleteRequest.requested_at.desc()",
    )

    @property
    def dept_name(self) -> str | None:
        """我方归属部门名称。"""
        return self.dept.dept_name if self.dept else None

    @property
    def server_count(self) -> int:
        """未删除服务器数量。"""
        return sum(1 for server in self.servers if server.deleted_at is None)

    @property
    def deployment_count(self) -> int:
        """未删除程序部署数量。"""
        return sum(1 for deployment in self.deployments if deployment.deleted_at is None)

    @property
    def database_count(self) -> int:
        """未删除数据库数量。"""
        return sum(1 for database in self.databases if database.deleted_at is None)

    @property
    def is_deleted(self) -> bool:
        """是否在回收站。"""
        return self.deleted_at is not None

    @property
    def delete_pending(self) -> bool:
        """是否存在待审批删除申请。"""
        return self.delete_requested_at is not None and self.deleted_at is None

    @property
    def pending_delete_request(self):
        """返回当前待审批申请，供详情页展示原因。"""
        return next((request for request in self.delete_requests if request.status == "pending"), None)
