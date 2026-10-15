"""全局检索接口。相似查重属于 AI 能力，见 /ai/similar。"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.schemas.search import ItemHit, SearchResult
from app.services import search_service

router = APIRouter(prefix="/search", tags=["检索"])


@router.get("", response_model=SearchResult, summary="全局检索")
def search(
    db: DbSession,
    _: CurrentUser,
    q: Annotated[str, Query(min_length=1, max_length=200, description="关键词")],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> SearchResult:
    result = search_service.search(db, q, limit=limit)
    return SearchResult(
        items=[ItemHit(item=hit["item"], snippet=hit["snippet"]) for hit in result["items"]],
        projects=result["projects"],
        tags=result["tags"],
        total=result["total"],
    )
