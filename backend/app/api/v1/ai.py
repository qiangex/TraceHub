"""AI 能力接口：自然语言录入、查重、摘要、周期报表。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status

from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access
from app.models import User
from app.schemas.ai import (
    AIStatusOut,
    AskAnswerOut,
    AskRequest,
    ParseRequest,
    ParseResultOut,
    QuickAddRequest,
    SimilarHit,
    SummarizeOut,
    WeeklyReportOut,
)
from app.schemas.item import ItemBrief, ItemDetail
from app.services import item_service
from app.services.ai import ingest, qa
from app.services.ai.provider import llm_available
from app.services.search_service import similar_items

router = APIRouter(prefix="/ai", tags=["AI"])

RECORD_MENUS = ("inbox", "records_ledger", "records_board", "records_search", "summary_worklogs")
ITEM_WRITE_MENUS = ("inbox", "records_ledger", "records_board")


@router.get("/status", response_model=AIStatusOut, summary="AI 能力状态")
def ai_status(_: Annotated[User, Depends(require_menu_access("sys_ai"))]) -> AIStatusOut:
    return AIStatusOut(
        enabled=llm_available(),
        provider=settings.ai_provider,
        model=settings.ai_model if llm_available() else "未配置",
    )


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
    )


@router.post(
    "/quick-add",
    response_model=ItemDetail,
    status_code=http_status.HTTP_201_CREATED,
    summary="一句话录入（解析并直接创建）",
)
def quick_add(
    payload: QuickAddRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*ITEM_WRITE_MENUS))],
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
    # auto_create 默认为 True，ingest_text 在创建成功时一定返回记录
    if item is None:
        raise HTTPException(status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR, detail="创建失败")
    return ItemDetail.model_validate(item)


@router.post("/draft", response_model=ParseResultOut, summary="一句话录入（只出草稿，不入库）")
def draft(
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
    )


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
    return SummarizeOut(**ingest.summarize_item(db, item))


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
        )
    )


@router.post("/ask", response_model=AskAnswerOut, summary="问答式检索")
def ask(
    payload: AskRequest,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("records_search"))],
) -> AskAnswerOut:
    """先把问题拆成筛选条件，再查库，最后组织回答。

    检索过程和结果一起返回，用户能看到"它是按什么条件查的"。
    """
    result = qa.answer(
        db,
        payload.question,
        limit=payload.limit,
        use_llm=payload.use_llm,
        data_scope=resolve_data_scope(db, user),
    )
    return AskAnswerOut(
        question=result["question"],
        answer=result["answer"],
        source=result["source"],
        conditions=result["conditions"],
        total=result["total"],
        items=[ItemBrief.model_validate(item) for item in result["items"]],
        query=result["query"],
    )
