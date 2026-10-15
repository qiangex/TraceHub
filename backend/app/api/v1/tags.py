"""标签管理。"""

from fastapi import APIRouter, status

from app.core.deps import CurrentUser, DbSession, WriterUser
from app.schemas.tag import TagCreate, TagOut, TagUpdate
from app.services import tag_service

router = APIRouter(prefix="/tags", tags=["标签"])


@router.get("", response_model=list[TagOut], summary="标签列表")
def list_tags(db: DbSession, _: CurrentUser) -> list[TagOut]:
    return [TagOut.model_validate(tag) for tag in tag_service.list_tags(db)]


@router.post("", response_model=TagOut, status_code=status.HTTP_201_CREATED, summary="新建标签")
def create_tag(payload: TagCreate, db: DbSession, _: WriterUser) -> TagOut:
    return TagOut.model_validate(tag_service.create_tag(db, payload))


@router.patch("/{tag_id}", response_model=TagOut, summary="更新标签")
def update_tag(tag_id: int, payload: TagUpdate, db: DbSession, _: WriterUser) -> TagOut:
    tag = tag_service.get_tag(db, tag_id)
    return TagOut.model_validate(tag_service.update_tag(db, tag, payload))


@router.delete("/{tag_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除标签")
def delete_tag(tag_id: int, db: DbSession, _: WriterUser) -> None:
    tag_service.delete_tag(db, tag_service.get_tag(db, tag_id))
