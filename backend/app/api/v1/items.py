"""记录（需求 / 整改问题 / 待跟进）接口。"""

from datetime import date
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from fastapi import status as http_status
from fastapi.responses import Response

from app.core.deps import CurrentUser, DbSession, WriterUser
from app.core.time import local_day_bounds
from app.schemas.common import Page
from app.schemas.item import (
    BoardColumn,
    ItemBatchRequest,
    ItemBatchResult,
    ItemBrief,
    ItemCreate,
    ItemDetail,
    ItemUpdate,
    LogCreate,
    LogOut,
    StatusChangeRequest,
)
from app.services import export_service, item_service
from app.services.item_service import ItemFilters

router = APIRouter(prefix="/items", tags=["记录"])


def item_filters(
    q: Annotated[str | None, Query(max_length=200, description="关键词，匹配标题/描述/原文/来源")] = None,
    project_id: Annotated[int | None, Query(description="项目 ID")] = None,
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
        q=q,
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


FiltersDep = Annotated[ItemFilters, Depends(item_filters)]
PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]


@router.get("", response_model=Page[ItemBrief], summary="记录列表")
def list_items(db: DbSession, _: CurrentUser, filters: FiltersDep, page: PageParam = 1, page_size: PageSizeParam = 20):
    items, total = item_service.list_items(db, filters, page=page, page_size=page_size)
    return Page[ItemBrief](
        items=[ItemBrief.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/board", response_model=list[BoardColumn], summary="看板数据")
def board(
    db: DbSession,
    _: CurrentUser,
    filters: FiltersDep,
    group_by: Annotated[str, Query(pattern="^(status|assignee|priority|project)$")] = "status",
):
    # 看板一次性拉取命中条件的记录，按分组列返回
    filters.sort = filters.sort if filters.sort != "-updated_at" else "priority"
    items, _total = item_service.list_items(db, filters, page=1, page_size=500)
    return [BoardColumn(**column) for column in item_service.board_columns(items, group_by)]


@router.post("", response_model=ItemDetail, status_code=http_status.HTTP_201_CREATED, summary="新建记录")
def create_item(payload: ItemCreate, db: DbSession, actor: WriterUser):
    return ItemDetail.model_validate(item_service.create_item(db, payload, actor))


# 注意：必须声明在 /{item_id} 之前，否则 "export" 会被当成 item_id 去解析。
@router.get("/export", summary="导出 CSV（按当前筛选条件）")
def export_items(db: DbSession, _: CurrentUser, filters: FiltersDep) -> Response:
    items = export_service.fetch_items(db, filters)
    name = export_service.filename()
    return Response(
        content=export_service.to_csv(items),
        media_type="text/csv; charset=utf-8",
        headers={
            # 中文文件名用 RFC 5987 的 filename*，同时给 ASCII 兜底
            "Content-Disposition": f"attachment; filename=\"tracehub.csv\"; filename*=UTF-8''{quote(name)}",
            "X-Total-Count": str(len(items)),
        },
    )


@router.post("/batch", response_model=ItemBatchResult, summary="批量改状态 / 改负责人 / 加减标签")
def batch_update(payload: ItemBatchRequest, db: DbSession, actor: WriterUser):
    updated, missing = item_service.batch_update(db, payload.ids, payload, actor)
    return ItemBatchResult(updated=updated, missing=missing)


@router.get("/{item_id}", response_model=ItemDetail, summary="记录详情")
def get_item(item_id: int, db: DbSession, _: CurrentUser):
    return ItemDetail.model_validate(item_service.get_item(db, item_id))


@router.patch("/{item_id}", response_model=ItemDetail, summary="更新记录")
def update_item(item_id: int, payload: ItemUpdate, db: DbSession, actor: WriterUser):
    item = item_service.get_item(db, item_id)
    return ItemDetail.model_validate(item_service.update_item(db, item, payload, actor))


@router.delete("/{item_id}", status_code=http_status.HTTP_204_NO_CONTENT, summary="删除记录（进回收站）")
def delete_item(item_id: int, db: DbSession, _: WriterUser) -> None:
    item_service.soft_delete(db, item_service.get_item(db, item_id))


@router.post("/{item_id}/restore", response_model=ItemDetail, summary="从回收站恢复")
def restore_item(item_id: int, db: DbSession, _: WriterUser):
    item = item_service.get_item(db, item_id, include_deleted=True)
    return ItemDetail.model_validate(item_service.restore(db, item))


@router.post("/{item_id}/status", response_model=ItemDetail, summary="变更状态")
def change_status(item_id: int, payload: StatusChangeRequest, db: DbSession, actor: WriterUser):
    item = item_service.get_item(db, item_id)
    return ItemDetail.model_validate(item_service.change_status(db, item, payload.to, actor, payload.note))


@router.get("/{item_id}/logs", response_model=list[LogOut], summary="跟进时间线")
def list_logs(item_id: int, db: DbSession, _: CurrentUser):
    item = item_service.get_item(db, item_id)
    return [LogOut.model_validate(log) for log in item.logs]


@router.post(
    "/{item_id}/logs",
    response_model=LogOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="追加跟进记录",
)
def add_log(item_id: int, payload: LogCreate, db: DbSession, actor: WriterUser):
    item = item_service.get_item(db, item_id)
    return LogOut.model_validate(item_service.add_log(db, item, payload.body, actor))
