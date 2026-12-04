"""被运维单位查询。"""

from dataclasses import dataclass

from fastapi import HTTPException, status
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_ops_scope
from app.models import OpsDatabase, OpsServer, OpsUnit


@dataclass
class OpsUnitFilters:
    """单位列表条件。"""

    keyword: str | None = None
    dept_id: int | None = None
    owner_id: int | None = None
    status: str | None = None
    environment_type: str | None = None
    database_type: str | None = None
    locked: bool | None = None
    deleted: bool | None = None
    pending_delete: bool | None = None
    sort: str = "-updated_at"


SORT_FIELDS = {
    "code": OpsUnit.code,
    "name": OpsUnit.name,
    "created_at": OpsUnit.created_at,
    "updated_at": OpsUnit.updated_at,
    "status": OpsUnit.status,
}


def apply_filters(stmt: Select, filters: OpsUnitFilters, data_scope: DataScope | None) -> Select:
    """套用单位列表条件。"""
    stmt = apply_ops_scope(stmt, data_scope)
    if filters.deleted is True:
        stmt = stmt.where(OpsUnit.deleted_at.is_not(None))
    elif filters.deleted is not True:
        stmt = stmt.where(OpsUnit.deleted_at.is_(None))
    if filters.pending_delete is True:
        stmt = stmt.where(OpsUnit.delete_requested_at.is_not(None), OpsUnit.deleted_at.is_(None))
    elif filters.pending_delete is False:
        stmt = stmt.where(OpsUnit.delete_requested_at.is_(None))
    if filters.keyword:
        pattern = f"%{filters.keyword.strip()}%"
        stmt = stmt.where(
            or_(
                OpsUnit.code.ilike(pattern),
                OpsUnit.name.ilike(pattern),
                OpsUnit.short_name.ilike(pattern),
                OpsUnit.contact_name.ilike(pattern),
            )
        )
    if filters.dept_id is not None:
        stmt = stmt.where(OpsUnit.dept_id == filters.dept_id)
    if filters.owner_id is not None:
        stmt = stmt.where(OpsUnit.owner_id == filters.owner_id)
    if filters.status:
        stmt = stmt.where(OpsUnit.status == filters.status)
    if filters.locked is not None:
        stmt = stmt.where(OpsUnit.is_locked.is_(filters.locked))
    if filters.environment_type:
        stmt = stmt.where(
            OpsUnit.servers.any(
                and_(
                    OpsServer.environment_type == filters.environment_type,
                    OpsServer.deleted_at.is_(None),
                )
            )
        )
    if filters.database_type:
        stmt = stmt.where(
            OpsUnit.databases.any(
                and_(
                    OpsDatabase.db_type == filters.database_type,
                    OpsDatabase.deleted_at.is_(None),
                )
            )
        )
    return stmt


def apply_sort(stmt: Select, sort: str) -> Select:
    """按请求字段排序，id 作为稳定分页次级排序。"""
    descending = sort.startswith("-")
    key = sort.lstrip("-+")
    column = SORT_FIELDS.get(key, OpsUnit.updated_at)
    return stmt.order_by(column.desc() if descending else column.asc(), OpsUnit.id.desc())


def _unit_load_options():
    """列表和详情都需要的关系，一次加载避免计数触发 N+1。"""
    return (
        selectinload(OpsUnit.servers),
        selectinload(OpsUnit.deployments),
        selectinload(OpsUnit.databases),
        selectinload(OpsUnit.delete_requests),
    )


def list_units(
    db: Session,
    filters: OpsUnitFilters,
    page: int,
    page_size: int,
    data_scope: DataScope | None,
) -> tuple[list[OpsUnit], int]:
    """分页查询单位。"""
    count_stmt = apply_filters(select(func.count(OpsUnit.id)).select_from(OpsUnit), filters, data_scope)
    total = db.execute(count_stmt).scalar_one()
    stmt = apply_filters(select(OpsUnit), filters, data_scope)
    stmt = apply_sort(stmt, filters.sort).options(*_unit_load_options())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    return list(db.execute(stmt).unique().scalars()), total


def get_unit(
    db: Session,
    unit_id: int,
    data_scope: DataScope | None,
    *,
    include_deleted: bool = False,
    for_update: bool = False,
) -> OpsUnit:
    """按 ID 读取单位，默认排除回收站。"""
    stmt = apply_ops_scope(select(OpsUnit).where(OpsUnit.id == unit_id), data_scope)
    if not include_deleted:
        stmt = stmt.where(OpsUnit.deleted_at.is_(None))
    if for_update:
        # 行锁查询不能带 LEFT JOIN 的 eager load，否则 PostgreSQL 拒绝 FOR UPDATE；
        # 调用方只会在事务里改状态，关联对象按需懒加载即可。
        stmt = stmt.with_for_update(of=OpsUnit).execution_options(populate_existing=True)
    else:
        stmt = stmt.options(*_unit_load_options())
    unit = db.execute(stmt).unique().scalar_one_or_none()
    if unit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="被运维单位不存在")
    return unit
