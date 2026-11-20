"""AI 智能能力接口：解析、录入、查重、总结与问答。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.menu_access import ITEM_DETAIL_MENUS, ITEM_READ_MENUS, ITEM_WRITE_MENUS
from app.core.permissions import PERM_ITEM_ADD
from app.models import User
from app.schemas.ai.ask import AiAskAnswerOut, AiAskRequest
from app.schemas.ai.ingest import AiParseRequest, AiParseResultOut, AiSimilarHit
from app.schemas.ai.report import AiSummarizeOut, AiWeeklyReportOut
from app.schemas.ledger.item import ItemBrief, ItemDetail
from app.services.ai import ask, ingest
from app.services.ledger.access import get_readable_item
from app.services.ledger.item import build_item_detail
from app.services.ledger.similarity import similar_items

router = APIRouter(prefix="/ai", tags=["AI"])


@router.post("/parse", response_model=AiParseResultOut, summary="解析自然语言为草稿")
def parse_item_draft(
    payload: AiParseRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access(*ITEM_WRITE_MENUS))],
) -> AiParseResultOut:
    """解析自然语言为草稿。"""
    return ingest.parse_item_draft(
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
def quick_create_item(
    payload: AiParseRequest,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ITEM_ADD, *ITEM_WRITE_MENUS))],
) -> ItemDetail:
    """一句话录入（解析并直接创建）。"""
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
    return build_item_detail(db, item, resolve_data_scope(db, actor))


@router.get("/similar", response_model=list[AiSimilarHit], summary="相似记录查重")
def list_similar_items(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_READ_MENUS))],
    title: Annotated[str, Query(min_length=1, max_length=255)],
    exclude_id: Annotated[int | None, Query()] = None,
    project_id: Annotated[int | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> list[AiSimilarHit]:
    """相似记录查重。"""
    hits = similar_items(
        db,
        title,
        exclude_id=exclude_id,
        project_id=project_id,
        limit=limit,
        data_scope=resolve_data_scope(db, user),
    )
    return [AiSimilarHit(item=ItemBrief.model_validate(hit["item"]), score=hit["score"]) for hit in hits]


@router.post("/items/{item_id}/summarize", response_model=AiSummarizeOut, summary="总结跟进记录")
def summarize_item(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_DETAIL_MENUS))],
) -> AiSummarizeOut:
    """总结跟进记录。"""
    item = get_readable_item(db, user, item_id)
    return AiSummarizeOut(**ingest.summarize_item(db, item, user_id=user.id))


@router.get("/weekly-report", response_model=AiWeeklyReportOut, summary="生成周期报表草稿")
def build_weekly_report(
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("summary_reports"))],
    days: Annotated[int, Query(ge=1, le=90)] = 7,
    project_id: Annotated[int | None, Query()] = None,
) -> AiWeeklyReportOut:
    """生成周期报表草稿。"""
    return AiWeeklyReportOut(
        **ingest.build_weekly_report(
            db,
            days=days,
            project_id=project_id,
            data_scope=resolve_data_scope(db, user),
            user_id=user.id,
        )
    )


@router.post("/ask", response_model=AiAskAnswerOut, summary="问答式检索")
def ask_question(
    payload: AiAskRequest,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access("search"))],
) -> AiAskAnswerOut:
    """先把问题拆成筛选条件，再查库，最后组织回答。

    检索过程和结果一起返回，用户能看到"它是按什么条件查的"。
    """
    result = ask.answer_question(
        db,
        payload.question,
        limit=payload.limit,
        use_llm=payload.use_llm,
        include_history=payload.include_history,
        data_scope=resolve_data_scope(db, user),
        user_id=user.id,
    )
    return AiAskAnswerOut(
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
