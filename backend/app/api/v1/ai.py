"""AI 能力接口：模型配置、调用审计与既有智能能力。"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_AI_LOG_VIEW, PERM_ITEM_ADD
from app.core.time import local_day_bounds
from app.db.base import utcnow
from app.models import User
from app.schemas.ai import (
    AskAnswerOut,
    AskRequest,
    ParseRequest,
    ParseResultOut,
    SimilarHit,
    SummarizeOut,
    WeeklyReportOut,
)
from app.schemas.ai_provider import (
    AiSettingOut,
    AiSettingUpdate,
    CallLogDetail,
    CallLogOptions,
    CallLogOut,
    CallLogSummary,
    ProviderCreate,
    ProviderModelsOut,
    ProviderOut,
    ProviderUpdate,
)
from app.schemas.common import Page
from app.schemas.item import ItemBrief, ItemDetail
from app.services import ai_provider_service, ai_setting_service, item_service
from app.services.ai import ingest, qa
from app.services.search_service import similar_items

router = APIRouter(prefix="/ai", tags=["AI"])

RECORD_MENUS = ("inbox", "records_ledger", "records_board", "search", "summary_worklogs")
ITEM_WRITE_MENUS = ("inbox", "records_ledger", "records_board")


@router.get("/settings", response_model=AiSettingOut, summary="AI 调用设置")
def get_settings(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_ai_models"))],
) -> AiSettingOut:
    return AiSettingOut.model_validate(ai_setting_service.resolve_ai_settings(db))


@router.patch("/settings", response_model=AiSettingOut, summary="更新 AI 调用设置")
def update_settings(
    payload: AiSettingUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:edit", "sys_ai_models"))],
) -> AiSettingOut:
    return AiSettingOut.model_validate(ai_setting_service.update_ai_settings(db, payload))


@router.get("/providers", response_model=list[ProviderOut], summary="模型配置列表")
def list_providers(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("sys_ai_models"))],
) -> list[ProviderOut]:
    return [ProviderOut.model_validate(provider) for provider in ai_provider_service.list_providers(db)]


@router.post(
    "/providers",
    response_model=ProviderOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="新增模型配置",
)
def create_provider(
    payload: ProviderCreate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:add", "sys_ai_models"))],
) -> ProviderOut:
    return ProviderOut.model_validate(ai_provider_service.create_provider(db, payload))


@router.patch("/providers/{provider_id}", response_model=ProviderOut, summary="更新模型配置")
def update_provider(
    provider_id: int,
    payload: ProviderUpdate,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:edit", "sys_ai_models"))],
) -> ProviderOut:
    provider = ai_provider_service.get_provider(db, provider_id)
    return ProviderOut.model_validate(ai_provider_service.update_provider(db, provider, payload))


@router.delete(
    "/providers/{provider_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除模型配置",
)
def delete_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:remove", "sys_ai_models"))],
) -> None:
    ai_provider_service.delete_provider(db, ai_provider_service.get_provider(db, provider_id))


@router.get("/providers/{provider_id}/models", response_model=ProviderModelsOut, summary="拉取模型列表")
def fetch_provider_models(
    provider_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission("ai:provider:test", "sys_ai_models"))],
) -> ProviderModelsOut:
    provider = ai_provider_service.get_provider(db, provider_id)
    models = ai_provider_service.refresh_provider_models(db, provider, user_id=actor.id)
    return ProviderModelsOut(
        provider_id=provider.id,
        models=models,
        current_model=provider.current_model,
        fetched_at=utcnow(),
    )


@router.post("/providers/{provider_id}/default", response_model=ProviderOut, summary="设为默认模型")
def set_default_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:edit", "sys_ai_models"))],
) -> ProviderOut:
    provider = ai_provider_service.get_provider(db, provider_id)
    return ProviderOut.model_validate(ai_provider_service.set_provider_role(db, provider, "default"))


@router.post("/providers/{provider_id}/fallback", response_model=ProviderOut, summary="设为备用模型")
def set_fallback_provider(
    provider_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission("ai:provider:edit", "sys_ai_models"))],
) -> ProviderOut:
    provider = ai_provider_service.get_provider(db, provider_id)
    return ProviderOut.model_validate(ai_provider_service.set_provider_role(db, provider, "fallback"))


@router.get("/call-logs", response_model=Page[CallLogOut], summary="模型调用记录")
def call_logs(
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
) -> Page[CallLogOut]:
    rows, total = ai_provider_service.list_call_logs(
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
    return Page[CallLogOut](
        items=[CallLogOut.model_validate(row) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/call-logs/summary", response_model=CallLogSummary, summary="模型调用统计")
def call_log_summary(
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
) -> CallLogSummary:
    return ai_provider_service.summarize_call_logs(
        db,
        start_at=local_day_bounds(start_date)[0] if start_date else None,
        end_at=local_day_bounds(end_date)[1] if end_date else None,
        provider_id=provider_id,
        model=model,
        success=success,
        call_type=call_type,
        scene=scene,
    )


@router.get("/call-logs/options", response_model=CallLogOptions, summary="调用记录筛选项")
def call_log_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
) -> CallLogOptions:
    return ai_provider_service.call_log_options(db)


@router.get("/call-logs/{log_id}", response_model=CallLogDetail, summary="调用记录详情")
def call_log_detail(
    log_id: int,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_permission(PERM_AI_LOG_VIEW, "sys_ai_logs"))],
) -> CallLogDetail:
    return CallLogDetail.model_validate(ai_provider_service.get_call_log(db, log_id))


@router.post("/parse", response_model=ParseResultOut, summary="解析自然语言为草稿")
def parse(
    payload: ParseRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*ITEM_WRITE_MENUS))],
) -> ParseResultOut:
    return ingest.parse_to_draft(
        db,
        payload.text,
        project_id=payload.project_id,
        use_llm=payload.use_llm,
        data_scope=resolve_data_scope(db, actor),
        user_id=actor.id,
    )


@router.post(
    "/quick-add",
    response_model=ItemDetail,
    status_code=http_status.HTTP_201_CREATED,
    summary="一句话录入（解析并直接创建）",
)
def quick_add(
    payload: ParseRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_ADD, *ITEM_WRITE_MENUS))],
) -> ItemDetail:
    _, item = ingest.ingest_text(
        db,
        payload.text,
        actor,
        project_id=payload.project_id,
        use_llm=payload.use_llm,
        source="quick-add",
        data_scope=resolve_data_scope(db, actor),
    )
    # ingest_text 在本路径下一定创建记录，只有创建失败才会返回 None
    if item is None:
        raise HTTPException(status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR, detail="创建失败")
    return ItemDetail.model_validate(item)


@router.get("/similar", response_model=list[SimilarHit], summary="相似记录查重")
def similar(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*RECORD_MENUS))],
    title: Annotated[str, Query(min_length=1, max_length=255)],
    exclude_id: Annotated[int | None, Query()] = None,
    project_id: Annotated[int | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[SimilarHit]:
    hits = similar_items(
        db,
        title,
        exclude_id=exclude_id,
        project_id=project_id,
        limit=limit,
        data_scope=resolve_data_scope(db, user),
    )
    return [SimilarHit(item=ItemBrief.model_validate(hit["item"]), score=hit["score"]) for hit in hits]


@router.post("/items/{item_id}/summarize", response_model=SummarizeOut, summary="总结跟进记录")
def summarize(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*RECORD_MENUS))],
) -> SummarizeOut:
    item = item_service.get_item(
        db,
        item_id,
        data_scope=resolve_data_scope(db, user),
    )
    return SummarizeOut(**ingest.summarize_item(db, item, user_id=user.id))


@router.get("/weekly-report", response_model=WeeklyReportOut, summary="生成周期报表草稿")
def report(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("summary_reports"))],
    days: Annotated[int, Query(ge=1, le=90)] = 7,
    project_id: Annotated[int | None, Query()] = None,
) -> WeeklyReportOut:
    return WeeklyReportOut(
        **ingest.weekly_report(
            db,
            days=days,
            project_id=project_id,
            data_scope=resolve_data_scope(db, user),
            user_id=user.id,
        )
    )


@router.post("/ask", response_model=AskAnswerOut, summary="问答式检索")
def ask(
    payload: AskRequest,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("search"))],
) -> AskAnswerOut:
    """先把问题拆成筛选条件，再查库，最后组织回答。

    检索过程和结果一起返回，用户能看到"它是按什么条件查的"。
    """
    result = qa.answer(
        db,
        payload.question,
        limit=payload.limit,
        use_llm=payload.use_llm,
        include_history=payload.include_history,
        data_scope=resolve_data_scope(db, user),
        user_id=user.id,
    )
    return AskAnswerOut(
        question=result["question"],
        answer=result["answer"],
        source=result["source"],
        conditions=result["conditions"],
        total=result["total"],
        items=[ItemBrief.model_validate(item) for item in result["items"]],
        documents=[
            {
                "document": hit.document,
                "version": hit.version,
                "snippet": hit.snippet,
                "locator": hit.locator,
                "match_type": hit.match_type,
                "score": hit.score,
                "ocr_used": bool(hit.version and hit.version.ocr_status == "done"),
                "duplicate_count": hit.duplicate_count,
            }
            for hit in result["documents"]
        ],
        document_total=result["document_total"],
        query=result["query"],
    )
