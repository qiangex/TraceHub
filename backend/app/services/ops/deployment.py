"""程序部署业务。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_ops_scope, can_access_user
from app.db.base import utcnow
from app.models import OpsDatabase, OpsDeployment, OpsServer, OpsUnit, User
from app.schemas.ops.deployment import OpsDeploymentCreate, OpsDeploymentUpdate
from app.services.ops.change_log import add_action_log, add_field_changes
from app.services.ops.server import get_server
from app.services.ops.unit.access import ensure_child_deletable, ensure_unit_editable
from app.services.ops.unit.query import get_unit

DEPLOYMENT_FIELDS = (
    "app_name",
    "app_version",
    "install_path",
    "deployer_id",
    "deployed_at",
    "status",
    "remark",
)

DEPLOYMENT_FIELD_LABELS = {
    "app_name": "程序名称",
    "app_version": "程序版本",
    "install_path": "安装位置",
    "deployer_id": "部署人",
    "deployed_at": "部署时间",
    "status": "运行状态",
    "remark": "备注",
}


def get_deployment(
    db: Session,
    deployment_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> OpsDeployment:
    """读取程序部署并校验单位范围。"""
    stmt = (
        select(OpsDeployment)
        .join(OpsUnit, OpsUnit.id == OpsDeployment.unit_id)
        .where(OpsDeployment.id == deployment_id)
        .options(selectinload(OpsDeployment.databases))
    )
    stmt = apply_ops_scope(stmt, data_scope)
    if not include_deleted:
        stmt = stmt.where(OpsDeployment.deleted_at.is_(None))
    deployment = db.execute(stmt).unique().scalar_one_or_none()
    if deployment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="程序部署不存在")
    return deployment


def list_deployments(
    db: Session,
    server_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[OpsDeployment]:
    """查询服务器上的程序部署。"""
    server = get_server(db, server_id, data_scope, include_deleted=include_deleted)
    stmt = (
        select(OpsDeployment)
        .where(OpsDeployment.server_id == server.id)
        .order_by(OpsDeployment.app_name, OpsDeployment.id)
        .options(selectinload(OpsDeployment.databases))
    )
    if not include_deleted:
        stmt = stmt.where(OpsDeployment.deleted_at.is_(None))
    return list(db.execute(stmt).scalars())


def list_unit_deployments(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
) -> list[OpsDeployment]:
    """查询单位下全部程序部署；父单位在回收站时仍返回其关联数据。"""
    get_unit(db, unit_id, data_scope, include_deleted=True)
    stmt = (
        select(OpsDeployment)
        .where(OpsDeployment.unit_id == unit_id)
        .order_by(OpsDeployment.app_name, OpsDeployment.id)
        .options(selectinload(OpsDeployment.databases))
    )
    if not include_deleted:
        stmt = stmt.where(OpsDeployment.deleted_at.is_(None))
    return list(db.execute(stmt).scalars())


def create_deployment(
    db: Session,
    server_id: int,
    payload: OpsDeploymentCreate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeployment:
    """新增程序部署。"""
    server = get_server(db, server_id, data_scope)
    unit = get_unit(db, server.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    db.refresh(server)
    if server.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="服务器不存在")
    deployer_name = _deployer_name(db, payload.deployer_id, data_scope)
    databases = _resolve_databases(db, unit.id, payload.database_ids)
    deployment = OpsDeployment(
        **payload.model_dump(exclude={"database_ids"}),
        unit=unit,
        server=server,
        deployer_name=deployer_name,
        created_by_id=actor.id,
        updated_by_id=actor.id,
    )
    deployment.databases = databases
    db.add(deployment)
    db.flush()
    add_action_log(
        db,
        unit,
        actor,
        entity_type="deployment",
        entity_id=deployment.id,
        entity_label=deployment.app_name,
        action="create",
        label="新增程序部署",
    )
    db.commit()
    db.refresh(deployment)
    return deployment


def update_deployment(
    db: Session,
    deployment: OpsDeployment,
    payload: OpsDeploymentUpdate,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeployment:
    """更新程序部署。"""
    unit = get_unit(db, deployment.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    data = payload.model_dump(exclude_unset=True, exclude={"database_ids"})
    changes = []
    for field_name in DEPLOYMENT_FIELDS:
        if field_name not in data or getattr(deployment, field_name) == data[field_name]:
            continue
        changes.append(
            (
                field_name,
                DEPLOYMENT_FIELD_LABELS[field_name],
                getattr(deployment, field_name),
                data[field_name],
                False,
            )
        )
        setattr(deployment, field_name, data[field_name])
    if "deployer_id" in data:
        deployment.deployer_name = _deployer_name(db, data["deployer_id"], data_scope)
    if payload.database_ids is not None:
        before = sorted(database.id for database in deployment.databases)
        deployment.databases = _resolve_databases(db, unit.id, payload.database_ids)
        after = sorted(database.id for database in deployment.databases)
        if before != after:
            changes.append(("database_ids", "关联数据库", before, after, False))
    if changes:
        deployment.updated_by_id = actor.id
        add_field_changes(
            db,
            unit,
            actor,
            entity_type="deployment",
            entity_id=deployment.id,
            entity_label=deployment.app_name,
            changes=changes,
        )
    db.commit()
    db.refresh(deployment)
    return deployment


def delete_deployment(
    db: Session,
    deployment: OpsDeployment,
    actor: User,
    data_scope: DataScope | None,
) -> None:
    """软删除程序部署。"""
    unit = get_unit(db, deployment.unit_id, data_scope, for_update=True)
    ensure_child_deletable(db, unit, actor)
    deployment.deleted_at = utcnow()
    deployment.deleted_by_id = actor.id
    add_action_log(
        db,
        unit,
        actor,
        entity_type="deployment",
        entity_id=deployment.id,
        entity_label=deployment.app_name,
        action="delete",
        label="程序部署移入回收站",
    )
    db.commit()


def restore_deployment(
    db: Session,
    deployment: OpsDeployment,
    actor: User,
    data_scope: DataScope | None,
) -> OpsDeployment:
    """恢复程序部署。"""
    unit = get_unit(db, deployment.unit_id, data_scope, for_update=True)
    ensure_unit_editable(unit)
    if deployment.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="程序部署不在回收站")
    server = db.get(OpsServer, deployment.server_id)
    if server is None or server.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="所属服务器已在回收站，请先恢复服务器")
    deployment.deleted_at = None
    deployment.deleted_by_id = None
    add_action_log(
        db,
        unit,
        actor,
        entity_type="deployment",
        entity_id=deployment.id,
        entity_label=deployment.app_name,
        action="restore",
        label="从回收站恢复程序部署",
    )
    db.commit()
    db.refresh(deployment)
    return deployment


def _deployer_name(db: Session, deployer_id: int | None, data_scope: DataScope | None) -> str | None:
    """返回部署人姓名快照。"""
    if deployer_id is None:
        return None
    user = db.get(User, deployer_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="部署人不存在或已停用")
    if not can_access_user(user, data_scope):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="部署人不在当前数据范围内")
    return user.display_name or user.username


def _resolve_databases(db: Session, unit_id: int, database_ids: list[int]) -> list[OpsDatabase]:
    """校验关联数据库属于同一单位且未删除。"""
    if not database_ids:
        return []
    unique_ids = sorted(set(database_ids))
    databases = list(
        db.execute(
            select(OpsDatabase).where(
                OpsDatabase.id.in_(unique_ids),
                OpsDatabase.unit_id == unit_id,
                OpsDatabase.deleted_at.is_(None),
            )
        ).scalars()
    )
    if len(databases) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="关联数据库不存在或不属于该单位")
    return databases
