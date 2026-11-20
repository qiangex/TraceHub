"""资料导入台账：解析草稿与提交入库。"""

from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope
from app.models import LibraryDocument, LibraryItemLink, User
from app.schemas.library.import_parse import LibraryImportCommitRequest
from app.schemas.library.import_task import LibraryDocumentCommitRequest
from app.services.ledger import attachment as attachment_service
from app.services.library import extract as library_extract
from app.services.library import storage as library_storage
from app.services.library.event import add_event
from app.services.library.parsing import assets, commit_entries, parse_document
from app.services.library.version import get_version


def parse_import(
    db: Session,
    document: LibraryDocument,
    *,
    version_id: int | None,
    mode: str,
    actor: User,
    data_scope: DataScope | None,
):
    """从资料当前版本解析台账草稿；旧格式和 PDF 先转成可解析文本。"""
    version = get_version(db, version_id, data_scope) if version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料还没有可导入版本")
    source = library_storage.read_bytes(version.storage_key)
    filename = version.original_filename
    extension = version.extension.lower()
    if extension in {".pdf", ".doc"}:
        text = "\n\n".join(chunk.content for chunk in version.chunks).strip()
        if not text:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="这份资料还没有可导入的正文")
        source = text.encode("utf-8")
        filename = f"{Path(filename).stem}.md"
        extension = ".md"
    elif extension == ".xls":
        converted = library_extract.sheet_source_bytes(version.storage_key, extension)
        if converted is None:
            text = "\n\n".join(chunk.content for chunk in version.chunks).strip()
            if not text:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="这份资料还没有可导入的正文")
            source = text.encode("utf-8")
            filename = f"{Path(filename).stem}.md"
            extension = ".md"
        else:
            source = converted
            filename = f"{Path(filename).stem}.xlsx"
            extension = ".xlsx"
    if extension not in {".md", ".markdown", ".txt", ".docx", ".xlsx"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="暂时无法从这种格式导入台账")
    return parse_document(
        db,
        filename,
        source,
        document.project_id,
        mode=mode,
        data_scope=data_scope,
        user_id=actor.id,
    )


def commit_import(
    db: Session,
    document: LibraryDocument,
    payload: LibraryDocumentCommitRequest,
    actor: User,
    data_scope: DataScope | None,
    *,
    import_task_id: int | None = None,
    batch_owner_id: int | None = None,
    commit: bool = True,
):
    """把导入草稿写入资料库或台账。"""
    version = get_version(db, payload.version_id, data_scope) if payload.version_id else document.current_version
    if version is None or version.document_id != document.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请选择这份资料的有效版本")
    base_payload = LibraryImportCommitRequest(
        import_id=payload.import_id,
        project_id=payload.project_id,
        assignee_id=payload.assignee_id,
        create_worklogs=payload.create_worklogs,
        entries=payload.entries,
    )
    result: dict | None = None
    try:
        result = commit_entries(
            db,
            base_payload,
            actor,
            data_scope=data_scope,
            batch_owner_id=batch_owner_id,
            commit=False,
        )
        for item_brief in result["items"]:
            existing = db.execute(
                select(LibraryItemLink).where(
                    LibraryItemLink.version_id == version.id,
                    LibraryItemLink.item_id == item_brief.id,
                    LibraryItemLink.relation_type == payload.relation_type,
                )
            ).scalar_one_or_none()
            if existing is None:
                db.add(
                    LibraryItemLink(
                        document_id=document.id,
                        version_id=version.id,
                        item_id=item_brief.id,
                        relation_type=payload.relation_type,
                        locator=payload.locator or {"imported_from": version.original_filename},
                        quote=payload.quote,
                        created_by=actor.id,
                    )
                )
        add_event(
            db,
            document.id,
            "import",
            f"从 V{version.version_no} 导入 {result['created']} 条记录",
            actor_id=actor.id,
            version_id=version.id,
            meta={"created": result["created"], "import_task_id": import_task_id},
        )
        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        db.rollback()
        if result is not None:
            for storage_key in result.get("_attachment_keys", []):
                attachment_service.delete_attachment_file(storage_key)
            if import_prefix := result.get("_import_prefix"):
                assets.discard_batch(import_prefix)
        raise
    if commit and (import_prefix := result.get("_import_prefix")):
        assets.discard_batch(import_prefix)
    return result
