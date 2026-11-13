"""运维数据库。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.ops_security import decrypt_ops_secret, mask_ops_secret
from app.db.base import Base, TimestampMixin


class OpsDatabase(Base, TimestampMixin):
    """运维单位的一套数据库连接信息。"""

    __tablename__ = "ops_databases"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(
        ForeignKey("ops_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    server_id: Mapped[int | None] = mapped_column(
        ForeignKey("ops_servers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    db_type: Mapped[str] = mapped_column(String(32), default="postgresql", nullable=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False)
    port: Mapped[int] = mapped_column(Integer, default=5432, nullable=False)
    database_name: Mapped[str] = mapped_column(String(128), nullable=False)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    secret_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    purpose: Mapped[str | None] = mapped_column(String(255), nullable=True)
    backup_policy: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_backup_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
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

    unit = relationship("OpsUnit", back_populates="databases", lazy="joined")
    server = relationship("OpsServer", back_populates="databases", lazy="joined")
    creator = relationship("User", foreign_keys=[created_by_id], lazy="joined")
    updater = relationship("User", foreign_keys=[updated_by_id], lazy="joined")
    deleter = relationship("User", foreign_keys=[deleted_by_id], lazy="select")
    deployments = relationship(
        "OpsDeployment",
        secondary="ops_deployment_databases",
        back_populates="databases",
        lazy="select",
    )

    @property
    def has_secret(self) -> bool:
        """是否已保存数据库密码。"""
        return bool(self.secret_encrypted)

    @property
    def secret_masked(self) -> str | None:
        """脱敏后的数据库密码。"""
        return mask_ops_secret(decrypt_ops_secret(self.secret_encrypted))

    @property
    def deployment_ids(self) -> list[int]:
        """关联部署 ID，供前端编辑表单回显。"""
        return sorted(deployment.id for deployment in self.deployments)
