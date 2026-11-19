"""附件上传、下载与删除。"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi import status as http_status
from fastapi.responses import StreamingResponse

from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.menu_access import ITEM_DETAIL_MENUS, ITEM_WRITE_MENUS
from app.core.permissions import (
    PERM_ATTACHMENT_ADD,
    PERM_ATTACHMENT_REMOVE,
)
from app.models import User
from app.schemas.common import Message
from app.schemas.ledger.attachment import AttachmentOut
from app.services.ledger import attachment as attachment_service
from app.services.ledger import item as item_service
from app.services.ledger.access import get_readable_item

router = APIRouter(prefix="/ledger", tags=["附件"])


@router.post(
    "/items/{item_id}/attachments",
    response_model=AttachmentOut,
    status_code=http_status.HTTP_201_CREATED,
    summary="上传附件",
)
def upload_item_attachment(
    item_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ATTACHMENT_ADD, *ITEM_WRITE_MENUS))],
    file: Annotated[UploadFile, File(description="截图、文档等")],
):
    """上传附件。"""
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
def download_item_attachment(
    attachment_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_DETAIL_MENUS))],
) -> StreamingResponse:
    """下载附件。"""
    attachment = attachment_service.get_attachment(db, attachment_id)
    get_readable_item(db, user, attachment.item_id)

    file = attachment_service.build_download_file(attachment)
    return StreamingResponse(file.chunks, media_type=file.media_type, headers=file.headers)


@router.get("/attachments/{attachment_id}/preview", summary="预览附件")
def preview_item_attachment(
    attachment_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*ITEM_DETAIL_MENUS))],
) -> StreamingResponse:
    """返回可安全内嵌预览的附件内容。"""
    attachment = attachment_service.get_attachment(db, attachment_id)
    get_readable_item(db, user, attachment.item_id)

    file = attachment_service.build_preview_file(attachment)
    return StreamingResponse(file.chunks, media_type=file.media_type, headers=file.headers)


@router.delete("/attachments/{attachment_id}", response_model=Message, summary="删除附件")
def delete_item_attachment(
    attachment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_ATTACHMENT_REMOVE, *ITEM_WRITE_MENUS))],
) -> Message:
    """删除附件。"""
    attachment = attachment_service.get_attachment(db, attachment_id)
    item_service.get_item(
        db,
        attachment.item_id,
        data_scope=resolve_data_scope(db, actor),
    )

    attachment_service.delete_attachment(db, attachment)
    return Message(detail="已删除")
