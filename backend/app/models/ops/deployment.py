"""程序部署与数据库关联。"""

from datetime import datetime

from sqlalchemy import Column, DateTime, ForeignKey, String, Table, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

ops_deployment_databases = Table(
    "ops_deployment_databases",
    Base.metadata,
    Column("deployment_id", ForeignKey("ops_deployments.id", ondelete="CASCADE"), primary_key=True),
    Column("database_id", ForeignKey("ops_databases.id", ondelete="CASCADE"), primary_key=True),
)


class OpsDeployment(Base, TimestampMixin):
    """某台服务器上的一套程序部署。"""

    __tablename__ = "ops_deployments"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(
        ForeignKey("ops_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    server_id: Mapped[int] = mapped_column(
        ForeignKey("ops_servers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    app_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    app_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    install_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    deployer_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    deployer_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    deployed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="running", nullable=False, index=True)
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    deleted_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )
    updated_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("sys_user.id", ondelete="SET NULL"), nullable=True
    )

    unit = relationship("OpsUnit", back_populates="deployments", lazy="joined")
    server = relationship("OpsServer", back_populates="deployments", lazy="joined")
    deployer = relationship("User", foreign_keys=[deployer_id], lazy="joined")
    creator = relationship("User", foreign_keys=[created_by_id], lazy="joined")
    updater = relationship("User", foreign_keys=[updated_by_id], lazy="joined")
    deleter = relationship("User", foreign_keys=[deleted_by_id], lazy="select")
    databases = relationship(
        "OpsDatabase",
        secondary=ops_deployment_databases,
        back_populates="deployments",
        lazy="select",
    )

    @property
    def database_ids(self) -> list[int]:
        """关联数据库 ID，供前端编辑表单回显。"""
        return sorted(database.id for database in self.databases)
