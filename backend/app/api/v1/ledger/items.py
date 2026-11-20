"""记录（需求 / 整改问题 / 待跟进）接口。"""

from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from fastapi.responses import Response

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.menu_access import ITEM_DETAIL_MENUS, ITEM_READ_MENUS, ITEM_WRITE_MENUS
from app.core.permissions import (
    PERM_ITEM_ADD,
    PERM_ITEM_EDIT,
    PERM_ITEM_REMOVE,
)
from app.core.time import local_day_bounds
from app.models import User
from app.schemas.common import Page
from app.schemas.ledger.item import (
    ItemBatchDeleteRequest,
    ItemBatchDeleteResult,
    ItemBrief,
    ItemCreate,
    ItemDetail,
    ItemPurgeRequest,
    ItemPurgeResult,
    ItemUpdate,
)
from app.schemas.ledger.item import (
    ItemBatchUpdateRequest as ItemBatchRequest,
)
from app.schemas.ledger.item import (
    ItemBatchUpdateResult as ItemBatchResult,
)
from app.schemas.ledger.item import (
    ItemBoardColumn as BoardColumn,
)
from app.schemas.ledger.item import (
    ItemStatusChangeRequest as StatusChangeRequest,
)
from app.schemas.ledger.update_log import UpdateLogCreate as LogCreate
from app.schemas.ledger.update_log import UpdateLogOut as LogOut
from app.services.ledger import export as export_service
from app.services.ledger import item as item_service
from app.services.ledger.access import get_readable_item
from app.services.ledger.item import ItemFilters

router = APIRouter(prefix="/ledger/items", tags=["记录"])


def get_item_filters(
    keyword: Annotated[str | None, Query(max_length=200, description="关键词，匹配标题/描述/原文/来源")] = None,
    project_id: Annotated[int | None, Query(description="项目 ID；0 表示未归类")] = None,
    item_type: Annotated[list[str] | None, Query(alias="type", description="类型，可多选")] = None,
    item_status: Annotated[list[str] | None, Query(alias="status", description="状态，可多选")] = None,
    priority: Annotated[list[str] | None, Query(description="优先级，可多选")] = None,
    assignee_id: Annotated[int | None, Query(description="负责人")] = None,
    reporter_id: Annotated[int | None, Query(description="提出人")] = None,
    tag_id: Annotated[int | None, Query(description="标签")] = None,
    due_before: Annotated[date | None, Query(description="截止日期早于")] = None,
    due_after: Annotated[date | None, Query(description="截止日期晚于")] = None,
    created_after: Annotated[date | None, Query(description="提出时间不早于（含当天）")] = None,
    created_before: Annotated[date | None, Query(description="提出时间不晚于（含当天）")] = None,
    completed_after: Annotated[date | None, Query(description="完成时间不早于（含当天）")] = None,
    completed_before: Annotated[date | None, Query(description="完成时间不晚于（含当天）")] = None,
    overdue_only: Annotated[bool, Query(description="只看超期")] = False,
    stale_only: Annotated[bool, Query(description="只看长期无更新")] = False,
    deleted: Annotated[bool | None, Query(description="回收站：true 只看已删除")] = None,
    include_deleted: Annotated[bool, Query(description="包含回收站")] = False,
    sort: Annotated[str, Query(description="排序字段，前缀 - 表示倒序")] = "-updated_at",
) -> ItemFilters:
    """列表筛选条件，任意组合。"""
    return ItemFilters(
        keyword=keyword,
        project_id=project_id,
        type=item_type or [],
        status=item_status or [],
        priority=priority or [],
        assignee_id=assignee_id,
        reporter_id=reporter_id,
        tag_id=tag_id,
        due_before=due_before,
        due_after=due_after,
        created_after=local_day_bounds(created_after)[0] if created_after else None,
        created_before=local_day_bounds(created_before)[1] if created_before else None,
        completed_after=local_day_bounds(completed_after)[0] if completed_after else None,
        completed_before=local_day_bounds(completed_before)[1] if completed_before else None,
        overdue_only=overdue_only,
        stale_only=stale_only,
        deleted=deleted,
        include_deleted=include_deleted,
        sort=sort,
    )


FiltersDep = Annotated[ItemFilters, Depends(get_item_filters)]
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_READ_MENUS))],
    filters: FiltersDep,
    page: PageParam = 1,
    page_size: PageSizeParam = 20,
):
    """记录列表。"""
    items, total = item_service.list_items(
        db,
        filters,
        page=page,
        page_size=page_size,
        data_scope=resolve_data_scope(db, user),
    )
    return Page[ItemBrief](
        items=[ItemBrief.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/board", response_model=list[BoardColumn], summary="看板数据")
def get_item_board(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("ledger_board"))],
    filters: FiltersDep,
    response: Response,
    page: PageParam = 1,
    page_size: PageSizeParam = 50,
    group_by: Annotated[str, Query(pattern="^(status|assignee|priority|project)$")] = "status",
):
    """看板数据。"""
    # 看板按列分页：每列只取当前页，同时返回该列总数
    filters.sort = filters.sort if filters.sort != "-updated_at" else "priority"
    data_scope = resolve_data_scope(db, user)

    if group_by == "status":
        columns = item_service.build_paged_board_columns(db, filters, page, page_size, data_scope)
        total = sum(column["total"] for column in columns)
        truncated = any(column["total"] > len(column["items"]) for column in columns)
    else:
        items, total = item_service.list_items(
            db,
            filters,
            page=1,
            page_size=500,
            data_scope=data_scope,
        )
        columns = item_service.build_board_columns(items, group_by)
        for column in columns:
            column["total"] = len(column["items"])
        truncated = total > len(items)

    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Truncated"] = str(truncated).lower()
    return [BoardColumn(**column) for column in columns]


@router.post("", response_model=ItemDetail, status_code=http_status.HTTP_201_CREATED, summary="新建记录")
def create_item(
    payload: ItemCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_ADD, *ITEM_WRITE_MENUS))],
):
    """新建记录。"""
    data_scope = resolve_data_scope(db, actor)
    return item_service.build_item_detail(
        db,
        item_service.create_item(
            db,
            payload,
            actor,
            data_scope=data_scope,
        ),
        data_scope,
    )


# 注意：必须声明在 /{item_id} 之前，否则 "export" 会被当成 item_id 去解析。
@router.get("/export", summary="导出 Excel（按当前筛选条件）")
def export_items(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_READ_MENUS))],
    filters: FiltersDep,
) -> Response:
    """导出 Excel（按当前筛选条件）。"""
    data_scope = resolve_data_scope(db, user)
    total = export_service.count_items(db, filters, data_scope=data_scope)
    items = export_service.fetch_items(db, filters, data_scope=data_scope)
    name = export_service.filename()
    return Response(
        content=export_service.to_xlsx(items),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            # 中文文件名用 RFC 5987 的 filename*，同时给 ASCII 兜底
            "Content-Disposition": f"attachment; filename=\"tracehub.xlsx\"; filename*=UTF-8''{quote(name)}",
            "X-Total-Count": str(total),
            "X-Truncated": str(total > len(items)).lower(),
        },
    )


@router.post("/batch", response_model=ItemBatchResult, summary="批量改状态 / 改项目 / 改负责人 / 加减标签")
def batch_update_items(
    payload: ItemBatchRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_EDIT, *ITEM_WRITE_MENUS))],
):
    """批量改状态 / 改项目 / 改负责人 / 加减标签。"""
    updated, missing = item_service.batch_update(
        db,
        payload.ids,
        payload,
        actor,
        data_scope=resolve_data_scope(db, actor),
    )
    return ItemBatchResult(updated=updated, missing=missing)


@router.post("/batch-delete", response_model=ItemBatchDeleteResult, summary="批量删除记录（进回收站）")
def batch_delete_items(
    payload: ItemBatchDeleteRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_REMOVE, *ITEM_WRITE_MENUS))],
):
    """批量删除记录（进回收站）。"""
    deleted, missing = item_service.batch_soft_delete(
        db,
        payload.ids,
        actor,
        data_scope=resolve_data_scope(db, actor),
    )
    return ItemBatchDeleteResult(deleted=deleted, missing=missing)


@router.post("/purge", response_model=ItemPurgeResult, summary="彻底删除回收站记录")
def purge_items(
    payload: ItemPurgeRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_REMOVE, *ITEM_WRITE_MENUS))],
):
    """彻底删除回收站记录。"""
    purged, missing = item_service.purge_items(
        db,
        payload.ids,
        payload.purge_all,
        data_scope=resolve_data_scope(db, actor),
    )
    return ItemPurgeResult(purged=purged, missing=missing)


@router.get("/{item_id}", response_model=ItemDetail, summary="记录详情")
def get_item(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_DETAIL_MENUS))],
):
    """记录详情。"""
    return item_service.build_item_detail(db, get_readable_item(db, user, item_id), resolve_data_scope(db, user))


@router.patch("/{item_id}", response_model=ItemDetail, summary="更新记录")
def update_item(
    item_id: int,
    payload: ItemUpdate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_EDIT, *ITEM_WRITE_MENUS))],
):
    """更新记录。"""
    data_scope = resolve_data_scope(db, actor)
    item = item_service.get_item(
        db,
        item_id,
        data_scope=data_scope,
    )
    return item_service.build_item_detail(
        db,
        item_service.update_item(
            db,
            item,
            payload,
            actor,
            data_scope=data_scope,
        ),
        data_scope,
    )


@router.delete("/{item_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除记录（进回收站）")
def delete_item(
    item_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_REMOVE, *ITEM_WRITE_MENUS))],
) -> None:
    """删除记录（进回收站）。"""
    item = item_service.get_item(
        db,
        item_id,
        data_scope=resolve_data_scope(db, actor),
    )
    item_service.soft_delete(db, item, actor)


@router.post("/{item_id}/restore", response_model=ItemDetail, summary="从回收站恢复")
def restore_item(
    item_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_EDIT, *ITEM_WRITE_MENUS))],
):
    """从回收站恢复。"""
    item = item_service.get_item(
        db,
        item_id,
        include_deleted=True,
        data_scope=resolve_data_scope(db, actor),
    )
    return item_service.build_item_detail(db, item_service.restore(db, item, actor), resolve_data_scope(db, actor))


@router.post("/{item_id}/status", response_model=ItemDetail, summary="变更状态")
def change_item_status(
    item_id: int,
    payload: StatusChangeRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_EDIT, *ITEM_WRITE_MENUS))],
):
    """变更状态。"""
    item = item_service.get_item(
        db,
        item_id,
        data_scope=resolve_data_scope(db, actor),
    )
    return item_service.build_item_detail(
        db, item_service.change_status(db, item, payload.to, actor, payload.note), resolve_data_scope(db, actor)
    )


@router.post(
    "/{item_id}/logs",
    response_model=LogOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="追加跟进记录",
)
def add_item_log(
    item_id: int,
    payload: LogCreate,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_EDIT, *ITEM_WRITE_MENUS))],
):
    """追加跟进记录。"""
    item = item_service.get_item(
        db,
        item_id,
        data_scope=resolve_data_scope(db, actor),
    )
    return LogOut.model_validate(item_service.add_log(db, item, payload.body, actor))
