"""AI 模型调用审计接口。"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.deps import DbSession, require_menu_permission
from app.core.permissions import PERM_AI_LOG_VIEW
from app.core.time import local_day_bounds
from app.models import User
from app.schemas.ai.call_log import (
    AiCallLogDetail,
    AiCallLogOptions,
    AiCallLogOut,
    AiCallLogSummary,
)
from app.schemas.common import Page
from app.services.ai import call_log as ai_call_log_service

router = APIRouter(prefix="/ai", tags=["AI"])


@router.get("/call-logs", response_model=Page[AiCallLogOut], summary="模型调用记录")
def list_call_logs(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
    start_date: Annotated[date | None, Query(description="调用日期不早于")] = None,
    end_date: Annotated[date | None, Query(description="调用日期不晚于")] = None,
    provider_id: Annotated[int | None, Query(description="模型配置 ID")] = None,
    model: Annotated[str | None, Query(max_length=200, description="模型名称")] = None,
    success: Annotated[bool | None, Query(description="调用是否成功")] = None,
    call_type: Annotated[
        Literal["business", "test", "model_refresh"] | None,
        Query(description="业务调用、测试或模型刷新"),
    ] = "business",
    scene: Annotated[str | None, Query(max_length=64, description="业务场景")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200, alias="pageSize")] = 20,
) -> Page[AiCallLogOut]:
    """模型调用记录。"""
    rows, total = ai_call_log_service.list_call_logs(
        db,
        start_at=local_day_bounds(start_date)[0] if start_date else None,
        end_at=local_day_bounds(end_date)[1] if end_date else None,
        provider_id=provider_id,
        model=model,
        success=success,
        call_type=call_type,
        scene=scene,
        page=page,
        page_size=page_size,
    )
    return Page[AiCallLogOut](
        items=[AiCallLogOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/call-logs/summary", response_model=AiCallLogSummary, summary="模型调用统计")
def get_call_log_summary(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
    start_date: Annotated[date | None, Query(description="调用日期不早于")] = None,
    end_date: Annotated[date | None, Query(description="调用日期不晚于")] = None,
    provider_id: Annotated[int | None, Query(description="模型配置 ID")] = None,
    model: Annotated[str | None, Query(max_length=200, description="模型名称")] = None,
    success: Annotated[bool | None, Query(description="调用是否成功")] = None,
    call_type: Annotated[
        Literal["business", "test", "model_refresh"] | None,
        Query(description="业务调用、测试或模型刷新"),
    ] = "business",
    scene: Annotated[str | None, Query(max_length=64, description="业务场景")] = None,
) -> AiCallLogSummary:
    """模型调用统计。"""
    return ai_call_log_service.summarize_call_logs(
        db,
        start_at=local_day_bounds(start_date)[0] if start_date else None,
        end_at=local_day_bounds(end_date)[1] if end_date else None,
        provider_id=provider_id,
        model=model,
        success=success,
        call_type=call_type,
        scene=scene,
    )


@router.get("/call-logs/options", response_model=AiCallLogOptions, summary="调用记录筛选项")
def list_call_log_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
) -> AiCallLogOptions:
    """调用记录筛选项。"""
    return ai_call_log_service.list_call_log_options(db)


@router.get("/call-logs/{log_id}", response_model=AiCallLogDetail, summary="调用记录详情")
def get_call_log_detail(
    log_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
) -> AiCallLogDetail:
    """调用记录详情。"""
    return AiCallLogDetail.model_validate(ai_call_log_service.get_call_log(db, log_id))
