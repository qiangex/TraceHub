"""服务器业务。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_ops_scope
from app.core.ops_security import decrypt_ops_secret, encrypt_ops_secret
from app.db.base import utcnow
from app.models import OpsServer, OpsUnit, User
from app.schemas.ops.server import OpsServerCreate, OpsServerSecretOut, OpsServerUpdate
from app.services.ops.change_log import add_action_log, add_field_changes
from app.services.ops.unit.access import ensure_child_deletable, ensure_unit_editable
from app.services.ops.unit.query import get_unit

SERVER_FIELDS = (
    "name",
    "environment_type",
    "server_type",
    "host",
    "ssh_port",
    "os",
    "login_username",
    "status",
    "remark",
)

SERVER_FIELD_LABELS = {
    "name": "服务器名称",
    "environment_type": "环境类型",
    "server_type": "服务器类型",
    "host": "服务器地址",
    "ssh_port": "SSH 端口",
    "os": "操作系统",
    "login_username": "登录账号",
    "status": "运行状态",
    "remark": "备注",
}


def get_server(
    db: Session,
    server_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> OpsServer:
    """按 ID 读取服务器并校验单位数据范围。"""
    stmt = (
        select(OpsServer)
        .join(OpsUnit, OpsUnit.id == OpsServer.unit_id)
        .where(OpsServer.id == server_id)
        .options(selectinload(OpsServer.deployments), selectinload(OpsServer.databases))
    )
    stmt = apply_ops_scope(stmt, data_scope)
    if not include_deleted:
        stmt = stmt.where(OpsServer.deleted_at.is_(None))
    server = db.execute(stmt).unique().scalar_one_or_none()
    if server is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    return server


def list_servers(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[OpsServer]:
    """查询单位下的服务器；父单位在回收站时仍返回其关联数据。"""
    get_unit(db, unit_id, data_scope, include_deleted=True)
    stmt = select(OpsServer).where(OpsServer.unit_id == unit_id).order_by(OpsServer.name, OpsServer.id)
    if not include_deleted:
        stmt = stmt.where(OpsServer.deleted_at.is_(None))
    return list(db.execute(stmt).scalars())


def create_server(
    db: Session,
    unit_id: int,
    payload: OpsServerCreate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsServer:
    """新增服务器。"""
    unit = get_unit(db, unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    server = OpsServer(
        **payload.model_dump(exclude={"secret"}),
        unit=unit,
        created_by_id=actor.id,
        updated_by_id=actor.id,
    )
    if payload.secret:
        server.secret_encrypted = encrypt_ops_secret(payload.secret)
        server.secret_updated_at = utcnow()
    db.add(server)
    db.flush()
    add_action_log(
        db,
        unit,
        actor,
        entity_type="server",
        entity_id=server.id,
        entity_label=server.name,
        action="create",
        label="新增服务器",
    )
    db.commit()
    db.refresh(server)
    return server


def update_server(
    db: Session,
    server: OpsServer,
    payload: OpsServerUpdate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsServer:
    """更新服务器并记录字段变化。"""
    unit = get_unit(db, server.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    data = payload.model_dump(exclude_unset=True, exclude={"secret", "clear_secret"})
    changes = []
    for field_name in SERVER_FIELDS:
        if field_name not in data or getattr(server, field_name) == data[field_name]:
            continue
        changes.append(
            (field_name, SERVER_FIELD_LABELS[field_name], getattr(server, field_name), data[field_name], False)
        )
        setattr(server, field_name, data[field_name])

    if payload.clear_secret:
        server.secret_encrypted = None
        server.secret_updated_at = utcnow()
        changes.append(("secret", "服务器密码", None, "已清空", True))
    elif payload.secret:
        server.secret_encrypted = encrypt_ops_secret(payload.secret)
        server.secret_updated_at = utcnow()
        changes.append(("secret", "服务器密码", None, "已修改", True))

    if changes:
        server.updated_by_id = actor.id
        add_field_changes(
            db,
            unit,
            actor,
            entity_type="server",
            entity_id=server.id,
            entity_label=server.name,
            changes=changes,
        )
    db.commit()
    db.refresh(server)
    return server


def delete_server(
    db: Session,
    server: OpsServer,
    actor: User,
    data_scope: DataScope | None,
) -> None:
    """软删除服务器；有活动部署或数据库时拒绝。"""
    unit = get_unit(db, server.unit_id, data_scope, for_update=True)
    ensure_child_deletable(db, unit, actor)
    active_deployments = sum(1 for deployment in server.deployments if deployment.deleted_at is None)
    active_databases = sum(1 for database in server.databases if database.deleted_at is None)
    if active_deployments or active_databases:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="服务器下仍有程序部署或数据库，请先处理关联数据",
        )
    server.deleted_at = utcnow()
    server.deleted_by_id = actor.id
    add_action_log(
        db,
        unit,
        actor,
        entity_type="server",
        entity_id=server.id,
        entity_label=server.name,
        action="delete",
        label="服务器移入回收站",
    )
    db.commit()


def restore_server(
    db: Session,
    server: OpsServer,
    actor: User,
    data_scope: DataScope | None,
) -> OpsServer:
    """恢复软删除服务器。"""
    unit = get_unit(db, server.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    if server.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="服务器不在回收站")
    server.deleted_at = None
    server.deleted_by_id = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="server",
        entity_id=server.id,
        entity_label=server.name,
        action="restore",
        label="从回收站恢复服务器",
    )
    db.commit()
    db.refresh(server)
    return server


def reveal_server_secret(
    db: Session,
    server: OpsServer,
    actor: User,
    data_scope: DataScope | None,
) -> OpsServerSecretOut:
    """返回服务器密码明文并写入查看审计。"""
    unit = get_unit(db, server.unit_id, data_scope)
    secret = decrypt_ops_secret(server.secret_encrypted)
    if not secret:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="服务器尚未设置密码")
    add_action_log(
        db,
        unit,
        actor,
        entity_type="server",
        entity_id=server.id,
        entity_label=server.name,
        action="secret_view",
        label="查看服务器密码",
    )
    db.commit()
    return OpsServerSecretOut(server_id=server.id, username=server.login_username, secret=secret)
