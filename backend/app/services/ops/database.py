"""数据库业务。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_ops_scope
from app.core.ops_security import decrypt_ops_secret, encrypt_ops_secret
from app.db.base import utcnow
from app.models import OpsDatabase, OpsDeployment, OpsServer, OpsUnit, User
from app.schemas.ops.database import OpsDatabaseCreate, OpsDatabaseSecretOut, OpsDatabaseUpdate
from app.services.ops.change_log import add_action_log, add_field_changes
from app.services.ops.unit.access import ensure_child_deletable, ensure_unit_editable
from app.services.ops.unit.query import get_unit

DATABASE_FIELDS = (
    "server_id",
    "name",
    "db_type",
    "host",
    "port",
    "database_name",
    "username",
    "version",
    "purpose",
    "backup_policy",
    "last_backup_at",
    "status",
    "remark",
)

DATABASE_FIELD_LABELS = {
    "server_id": "所属服务器",
    "name": "数据库名称",
    "db_type": "数据库类型",
    "host": "数据库主机",
    "port": "数据库端口",
    "database_name": "实际库名",
    "username": "数据库用户名",
    "version": "数据库版本",
    "purpose": "用途",
    "backup_policy": "备份策略",
    "last_backup_at": "最近备份时间",
    "status": "运行状态",
    "remark": "备注",
}


def get_database(
    db: Session,
    database_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> OpsDatabase:
    """读取数据库记录并校验单位范围。"""
    stmt = (
        select(OpsDatabase)
        .join(OpsUnit, OpsUnit.id == OpsDatabase.unit_id)
        .where(OpsDatabase.id == database_id)
        .options(selectinload(OpsDatabase.deployments))
    )
    stmt = apply_ops_scope(stmt, data_scope)
    if not include_deleted:
        stmt = stmt.where(OpsDatabase.deleted_at.is_(None))
    database = db.execute(stmt).unique().scalar_one_or_none()
    if database is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="数据库记录不存在")
    return database


def list_databases(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[OpsDatabase]:
    """查询单位下的数据库；父单位在回收站时仍返回其关联数据。"""
    get_unit(db, unit_id, data_scope, include_deleted=True)
    stmt = (
        select(OpsDatabase)
        .where(OpsDatabase.unit_id == unit_id)
        .order_by(OpsDatabase.name, OpsDatabase.id)
        .options(selectinload(OpsDatabase.deployments))
    )
    if not include_deleted:
        stmt = stmt.where(OpsDatabase.deleted_at.is_(None))
    return list(db.execute(stmt).scalars())


def create_database(
    db: Session,
    unit_id: int,
    payload: OpsDatabaseCreate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDatabase:
    """新增数据库。"""
    unit = get_unit(db, unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    server = _ensure_server(db, unit.id, payload.server_id)
    deployments = _resolve_deployments(db, unit.id, payload.deployment_ids)
    database = OpsDatabase(
        **payload.model_dump(exclude={"secret", "deployment_ids", "server_id"}),
        unit=unit,
        server=server,
        created_by_id=actor.id,
        updated_by_id=actor.id,
    )
    if payload.secret:
        database.secret_encrypted = encrypt_ops_secret(payload.secret)
        database.secret_updated_at = utcnow()
    database.deployments = deployments
    db.add(database)
    db.flush()
    add_action_log(
        db,
        unit,
        actor,
        entity_type="database",
        entity_id=database.id,
        entity_label=database.name,
        action="create",
        label="新增数据库",
    )
    db.commit()
    db.refresh(database)
    return database


def update_database(
    db: Session,
    database: OpsDatabase,
    payload: OpsDatabaseUpdate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDatabase:
    """更新数据库并记录字段变化。"""
    unit = get_unit(db, database.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    data = payload.model_dump(exclude_unset=True, exclude={"secret", "clear_secret", "deployment_ids"})
    if "server_id" in data:
        _ensure_server(db, unit.id, data["server_id"])
    changes = []
    for field_name in DATABASE_FIELDS:
        if field_name not in data or getattr(database, field_name) == data[field_name]:
            continue
        changes.append(
            (
                field_name,
                DATABASE_FIELD_LABELS[field_name],
                getattr(database, field_name),
                data[field_name],
                False,
            )
        )
        setattr(database, field_name, data[field_name])
    if payload.clear_secret:
        database.secret_encrypted = None
        database.secret_updated_at = utcnow()
        changes.append(("secret", "数据库密码", None, "已清空", True))
    elif payload.secret:
        database.secret_encrypted = encrypt_ops_secret(payload.secret)
        database.secret_updated_at = utcnow()
        changes.append(("secret", "数据库密码", None, "已修改", True))
    if payload.deployment_ids is not None:
        before = sorted(deployment.id for deployment in database.deployments)
        database.deployments = _resolve_deployments(db, unit.id, payload.deployment_ids)
        after = sorted(deployment.id for deployment in database.deployments)
        if before != after:
            changes.append(("deployment_ids", "关联程序", before, after, False))
    if changes:
        database.updated_by_id = actor.id
        add_field_changes(
            db,
            unit,
            actor,
            entity_type="database",
            entity_id=database.id,
            entity_label=database.name,
            changes=changes,
        )
    db.commit()
    db.refresh(database)
    return database


def delete_database(
    db: Session,
    database: OpsDatabase,
    actor: User,
    data_scope: DataScope | None,
) -> None:
    """软删除数据库。"""
    unit = get_unit(db, database.unit_id, data_scope, for_update=True)
    ensure_child_deletable(db, unit, actor)
    database.deleted_at = utcnow()
    database.deleted_by_id = actor.id
    add_action_log(
        db,
        unit,
        actor,
        entity_type="database",
        entity_id=database.id,
        entity_label=database.name,
        action="delete",
        label="数据库移入回收站",
    )
    db.commit()


def restore_database(
    db: Session,
    database: OpsDatabase,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDatabase:
    """恢复数据库。"""
    unit = get_unit(db, database.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    if database.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="数据库不在回收站")
    if database.server_id is not None:
        server = db.get(OpsServer, database.server_id)
        if server is None or server.deleted_at is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="所属服务器已在回收站，请先恢复服务器或解除关联",
            )
    database.deleted_at = None
    database.deleted_by_id = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="database",
        entity_id=database.id,
        entity_label=database.name,
        action="restore",
        label="从回收站恢复数据库",
    )
    db.commit()
    db.refresh(database)
    return database


def reveal_database_secret(
    db: Session,
    database: OpsDatabase,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDatabaseSecretOut:
    """返回数据库密码明文并写入查看审计。"""
    unit = get_unit(db, database.unit_id, data_scope)
    secret = decrypt_ops_secret(database.secret_encrypted)
    if not secret:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="数据库尚未设置密码")
    add_action_log(
        db,
        unit,
        actor,
        entity_type="database",
        entity_id=database.id,
        entity_label=database.name,
        action="secret_view",
        label="查看数据库密码",
    )
    db.commit()
    return OpsDatabaseSecretOut(database_id=database.id, username=database.username, secret=secret)


def _ensure_server(db: Session, unit_id: int, server_id: int | None) -> OpsServer | None:
    """校验数据库关联服务器属于同一单位。"""
    if server_id is None:
        return None
    server = db.get(OpsServer, server_id)
    if server is None or server.unit_id != unit_id or server.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="所属服务器不存在或不属于该单位")
    return server


def _resolve_deployments(db: Session, unit_id: int, deployment_ids: list[int]) -> list[OpsDeployment]:
    """校验关联程序部署属于同一单位。"""
    if not deployment_ids:
        return []
    unique_ids = sorted(set(deployment_ids))
    deployments = list(
        db.execute(
            select(OpsDeployment).where(
                OpsDeployment.id.in_(unique_ids),
                OpsDeployment.unit_id == unit_id,
                OpsDeployment.deleted_at.is_(None),
            )
        ).scalars()
    )
    if len(deployments) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联程序不存在或不属于该单位")
    return deployments
