"""运维档案附件接口。"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi import status as http_status
from fastapi.responses import StreamingResponse

from app.api.v1.ops.shared import OPS_READ_MENUS, OPS_WRITE_MENUS
from app.core.data_scope import resolve_data_scope
from app.core.deps import DbSession, require_menu_access, require_menu_permission
from app.core.permissions import PERM_OPS_ATTACHMENT_ADD, PERM_OPS_ATTACHMENT_REMOVE
from app.core.storage import content_disposition, get_storage
from app.models import User
from app.schemas.ops import OpsAttachmentOut
from app.services.ops import attachment as attachment_service
from app.services.ops.attachment import OpsAttachmentUpload
from app.services.ops.unit.query import get_unit

router = APIRouter(prefix="/ops", tags=["运维附件"])


@router.get("/units/{unit_id}/attachments", response_model=list[OpsAttachmentOut], summary="附件列表")
def list_attachments(
    unit_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
    include_deleted: Annotated[bool, Query(description="包含已删除附件")] = False,
):
    """附件列表。"""
    return [
        OpsAttachmentOut.model_validate(attachment)
        for attachment in attachment_service.list_attachments(
            db,
            unit_id,
            resolve_data_scope(db, user),
            include_deleted=include_deleted,
        )
    ]


@router.post(
    "/units/{unit_id}/attachments",
    response_model=list[OpsAttachmentOut],
    status_code=http_status.HTTP_201_CREATED,
    summary="批量上传附件",
)
def upload_attachments(
    unit_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_ATTACHMENT_ADD, *OPS_WRITE_MENUS))],
    files: Annotated[list[UploadFile], File(description="运维档案附件，可多选")],
):
    """一次上传一个或多个附件。"""
    data_scope = resolve_data_scope(db, actor)
    unit = get_unit(db, unit_id, data_scope)
    attachments = attachment_service.create_attachments_from_upload(
        db,
        unit,
        actor,
        uploads=[
            OpsAttachmentUpload(
                filename=file.filename or "attachment",
                content_type=file.content_type,
                stream=file.file,
            )
            for file in files
        ],
    )
    return [OpsAttachmentOut.model_validate(attachment) for attachment in attachments]


@router.get("/attachments/{attachment_id}/preview", summary="预览附件")
def preview_attachment(
    attachment_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
) -> StreamingResponse:
    """返回可安全内嵌预览的附件内容。"""
    attachment = attachment_service.get_attachment(db, attachment_id, resolve_data_scope(db, user))
    content_type = (attachment.content_type or "").split(";", 1)[0].strip().lower()
    if content_type not in attachment_service.OPS_PREVIEW_TYPES:
        raise HTTPException(
            status_code=http_status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="该文件类型不支持在线预览，请下载查看",
        )
    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return StreamingResponse(
        storage.iter_bytes(attachment.storage_key),
        media_type=content_type,
        headers={
            "Content-Disposition": content_disposition(attachment.filename, inline=True),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "sandbox",
        },
    )


@router.get("/attachments/{attachment_id}/download", summary="下载附件")
def download_attachment(
    attachment_id: int,
    db: DbSession,
    user: Annotated[User, Depends(require_menu_access(*OPS_READ_MENUS))],
) -> StreamingResponse:
    """下载附件。"""
    attachment = attachment_service.get_attachment(db, attachment_id, resolve_data_scope(db, user))
    storage = get_storage()
    if not storage.exists(attachment.storage_key):
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")
    return StreamingResponse(
        storage.iter_bytes(attachment.storage_key),
        media_type=attachment.content_type or "application/octet-stream",
        headers={
            "Content-Disposition": content_disposition(attachment.filename),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.delete(
    "/attachments/{attachment_id}",
    status_code=http_status.HTTP_204_NO_CONTENT,
    summary="删除附件",
)
def delete_attachment(
    attachment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_ATTACHMENT_REMOVE, *OPS_WRITE_MENUS))],
) -> None:
    """附件移入回收站。"""
    data_scope = resolve_data_scope(db, actor)
    attachment = attachment_service.get_attachment(db, attachment_id, data_scope)
    attachment_service.delete_attachment(db, attachment, actor, data_scope)


@router.post(
    "/attachments/{attachment_id}/restore",
    response_model=OpsAttachmentOut,
    summary="恢复附件",
)
def restore_attachment(
    attachment_id: int,
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_permission(PERM_OPS_ATTACHMENT_ADD, *OPS_WRITE_MENUS))],
):
    """恢复附件。"""
    data_scope = resolve_data_scope(db, actor)
    attachment = attachment_service.get_attachment(db, attachment_id, data_scope, include_deleted=True)
    return OpsAttachmentOut.model_validate(attachment_service.restore_attachment(db, attachment, actor, data_scope))
