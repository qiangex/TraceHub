"""附件上传、下载与删除。"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi import status as http_status
from fastapi.responses import StreamingResponse

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import (
    PERM_ATTACHMENT_ADD,
    PERM_ATTACHMENT_REMOVE,
    has_any_menu_access,
)
from app.core.storage import content_disposition, get_storage
from app.models import Attachment, User
from app.schemas.common import Message
from app.schemas.item import AttachmentOut
from app.services import attachment_service, item_service, library_service

router = APIRouter(tags=["附件"])

RECORD_READ_MENUS = ("inbox", "records_ledger", "records_board", "search", "summary_worklogs")
RECORD_DETAIL_READ_MENUS = (*RECORD_READ_MENUS, "records_library")
RECORD_WRITE_MENUS = ("inbox", "records_ledger", "records_board")


def _get_readable_item(db: DbSession, user: User, item_id: int):
    data_scope = resolve_data_scope(db, user)
    if has_any_menu_access(db, user, RECORD_READ_MENUS):
        return item_service.get_item(db, item_id, data_scope=data_scope)
    return library_service.get_linked_item(db, item_id, data_scope)


@router.get("/items/{item_id}/attachments", response_model=list[AttachmentOut], summary="附件列表")
def list_attachments(
    item_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*RECORD_DETAIL_READ_MENUS))],
):
    item = _get_readable_item(db, user, item_id)
    return [AttachmentOut.model_validate(attachment) for attachment in item.attachments]


@router.post(
    "/items/{item_id}/attachments",
    response_model=AttachmentOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="上传附件",
)
def upload_attachment(
    item_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ATTACHMENT_ADD, *RECORD_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="截图、文档等")],
):
    item = item_service.get_item(
        db,
        item_id,
        data_scope=resolve_data_scope(db, actor),
    )
    attachment = attachment_service.create_attachment_from_upload(
        db,
        item,
        actor,
        filename=file.filename or "attachment",
        content_type=file.content_type,
        stream=file.file,
    )
    item_service.add_log(db, item, f"上传了附件「{attachment.filename}」", actor, kind="system")
    return AttachmentOut.model_validate(attachment)


@router.get("/attachments/{attachment_id}/download", summary="下载附件")
def download_attachment(
    attachment_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*RECORD_DETAIL_READ_MENUS))],
) -> StreamingResponse:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件不存在")
    _get_readable_item(db, user, attachment.item_id)

    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")

    return StreamingResponse(
        storage.iter_bytes(attachment.storage_key),
        media_type=attachment.content_type or "application/octet-stream",
        headers={"Content-Disposition": content_disposition(attachment.filename)},
    )


@router.delete("/attachments/{attachment_id}", response_model=Message, summary="删除附件")
def delete_attachment(
    attachment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ATTACHMENT_REMOVE, *RECORD_WRITE_MENUS))],
) -> Message:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件不存在")
    item_service.get_item(
        db,
        attachment.item_id,
        data_scope=resolve_data_scope(db, actor),
    )

    storage_key = attachment.storage_key
    db.delete(attachment)
    db.commit()
    attachment_service.delete_attachment_file(storage_key)
    return Message(detail="已删除")
