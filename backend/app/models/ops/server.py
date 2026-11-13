"""运维服务器。"""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.ops_security import decrypt_ops_secret, mask_ops_secret
from app.db.base import Base, TimestampMixin


class OpsServer(Base, TimestampMixin):
    """一台被运维服务器；同一服务器上可以部署多套程序。"""

    __tablename__ = "ops_servers"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(
        ForeignKey("ops_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    environment_type: Mapped[str] = mapped_column(String(24), default="production", nullable=False, index=True)
    server_type: Mapped[str] = mapped_column(String(24), default="vm", nullable=False)
    host: Mapped[str] = mapped_column(String(255), nullable=False)
    ssh_port: Mapped[int] = mapped_column(Integer, default=22, nullable=False)
    os: Mapped[str | None] = mapped_column(String(128), nullable=True)
    login_username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    secret_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    secret_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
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

    unit = relationship("OpsUnit", back_populates="servers", lazy="joined")
    deployments = relationship(
        "OpsDeployment",
        back_populates="server",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="select",
    )
    databases = relationship(
        "OpsDatabase",
        back_populates="server",
        passive_deletes=True,
        lazy="select",
    )
    creator = relationship("User", foreign_keys=[created_by_id], lazy="joined")
    updater = relationship("User", foreign_keys=[updated_by_id], lazy="joined")
    deleter = relationship("User", foreign_keys=[deleted_by_id], lazy="select")

    @property
    def has_secret(self) -> bool:
        """是否已保存服务器密码。"""
        return bool(self.secret_encrypted)

    @property
    def secret_masked(self) -> str | None:
        """脱敏后的服务器密码。"""
        return mask_ops_secret(decrypt_ops_secret(self.secret_encrypted))
