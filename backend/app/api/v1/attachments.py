"""附件上传、下载与删除。"""

import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi import status as http_status
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession, WriterUser
from app.models import Attachment
from app.schemas.common import Message
from app.schemas.item import AttachmentOut
from app.services import item_service

router = APIRouter(tags=["附件"])


def _storage_root() -> Path:
    root = Path(settings.storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


@router.get("/items/{item_id}/attachments", response_model=list[AttachmentOut], summary="附件列表")
def list_attachments(item_id: int, db: DbSession, _: CurrentUser):
    item = item_service.get_item(db, item_id)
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
    actor: WriterUser,
    file: Annotated[UploadFile, File(description="截图、文档等")],
):
    item = item_service.get_item(db, item_id)
    item_service.add_log(db, item, f"上传了附件「{file.filename}」", actor, kind="system")

    content = file.file.read()
    size_mb = len(content) / 1024 / 1024
    if size_mb > settings.max_upload_mb:
        raise HTTPException(
            status_code=http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )

    suffix = Path(file.filename or "").suffix
    storage_key = f"{item.id}/{uuid.uuid4().hex}{suffix}"
    target = _storage_root() / storage_key
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)

    attachment = Attachment(
        item_id=item.id,
        uploader_id=actor.id,
        filename=file.filename or target.name,
        storage_key=storage_key,
        content_type=file.content_type,
        size=len(content),
    )
    db.add(attachment)
    db.commit()
    db.refresh(attachment)
    return AttachmentOut.model_validate(attachment)


@router.get("/attachments/{attachment_id}/download", summary="下载附件")
def download_attachment(attachment_id: int, db: DbSession, _: CurrentUser) -> FileResponse:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件不存在")

    path = _storage_root() / attachment.storage_key
    if not path.exists():
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件文件已丢失")

    return FileResponse(
        path, filename=attachment.filename, media_type=attachment.content_type or "application/octet-stream"
    )


@router.delete("/attachments/{attachment_id}", response_model=Message, summary="删除附件")
def delete_attachment(attachment_id: int, db: DbSession, _: WriterUser) -> Message:
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="附件不存在")

    path = _storage_root() / attachment.storage_key
    path.unlink(missing_ok=True)
    db.delete(attachment)
    db.commit()
    return Message(detail="已删除")
