"""文档导入接口：上传解析出草稿，确认后写成记录。"""

from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi import status as http_status

from app.core.config import settings
from app.core.data_scope import resolve_data_scope
from app.core.deps import CurrentUser, DbSession, require_menu_access
from app.models import User
from app.schemas.document import (
    DocumentCommitRequest,
    DocumentCommitResult,
    DocumentOptions,
    DocumentParseResult,
)
from app.services.documents import commit_entries, get_document_options, parse_document

router = APIRouter(prefix="/documents", tags=["文档导入"])


@router.get("/options", response_model=DocumentOptions, summary="文档导入能力与限制")
def document_options(
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("records_ledger"))],
) -> DocumentOptions:
    return get_document_options(db)


@router.post("/parse", response_model=DocumentParseResult, summary="上传文档并解析成记录草稿")
def parse_uploaded_document(
    db: DbSession,
    actor: Annotated[User, Depends(require_menu_access("records_ledger"))],
    file: Annotated[UploadFile, File(description="md / txt / docx / xlsx")],
    project_id: Annotated[int | None, Query(description="限定项目，解析时优先匹配它")] = None,
    mode: Annotated[
        str,
        Query(
            pattern="^(auto|rule|ai)$",
            description="auto 先规则、切不动再用大模型；rule 只用规则；ai 直接用大模型",
        ),
    ] = "auto",
) -> DocumentParseResult:
    content = file.file.read()
    if not content:
        raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="文件是空的")
    if len(content) / 1024 / 1024 > settings.max_upload_mb:
        raise HTTPException(
            status_code=http_status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"文件超过 {settings.max_upload_mb}MB 限制",
        )
    return parse_document(
        db,
        file.filename or "",
        content,
        project_id,
        mode=mode,
        data_scope=resolve_data_scope(db, actor),
        user_id=actor.id,
    )


@router.post("/commit", response_model=DocumentCommitResult, summary="确认草稿并生成记录")
def commit_document_entries(
    payload: DocumentCommitRequest,
    db: DbSession,
    _: Annotated[User, Depends(require_menu_access("records_ledger"))],
    actor: CurrentUser,
):
    result = commit_entries(
        db,
        payload,
        actor,
        data_scope=resolve_data_scope(db, actor),
    )
    return DocumentCommitResult.model_validate(result)
