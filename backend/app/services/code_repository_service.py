"""代码仓库、SVN 手动拉取与开发活动统计。"""

import logging
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.data_scope import (
    DataScope,
    apply_commit_scope,
    apply_repository_scope,
    apply_worklog_scope,
)
from app.core.svn_security import decrypt_svn_password, encrypt_svn_password
from app.core.time import local_day_bounds
from app.db.base import utcnow
from app.models import (
    CodeCommit,
    CodeRepository,
    Item,
    LogKind,
    UpdateLog,
    User,
    Worklog,
)
from app.schemas.code_repository import (
    CodeCommitDetailOut,
    CodeCommitOut,
    RepositoryCreate,
    RepositorySyncOut,
    RepositoryUpdate,
    SvnPathData,
    SvnRevisionData,
)
from app.services import project_service, svn_service
from app.services.item_refs import collect_referenced_items

logger = logging.getLogger(__name__)


def list_repositories(db: Session, data_scope: DataScope | None = None) -> list[CodeRepository]:
    stmt = apply_repository_scope(
        select(CodeRepository),
        data_scope,
    )
    return list(db.execute(stmt.order_by(CodeRepository.is_active.desc(), CodeRepository.name)).scalars())


def get_repository(
    db: Session,
    repository_id: int,
    data_scope: DataScope | None = None,
) -> CodeRepository:
    """读取仓库；刷新会话缓存，确保轮询能看到后台任务刚写入的状态。"""
    stmt = apply_repository_scope(
        select(CodeRepository)
        .where(CodeRepository.id == repository_id)
        .execution_options(populate_existing=True),
        data_scope,
    )
    repository = db.execute(stmt).scalar_one_or_none()
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代码仓库不存在")
    return repository


def get_commit(
    db: Session,
    commit_id: int,
    data_scope: DataScope | None = None,
) -> CodeCommit:
    stmt = apply_commit_scope(
        select(CodeCommit)
        .where(CodeCommit.id == commit_id)
        .options(selectinload(CodeCommit.items))
        .execution_options(populate_existing=True),
        data_scope,
    )
    commit = db.execute(stmt).scalar_one_or_none()
    if commit is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="提交记录不存在")
    return commit


def create_repository(
    db: Session,
    payload: RepositoryCreate,
    data_scope: DataScope | None = None,
) -> CodeRepository:
    _ensure_unique(db, payload.name)
    if payload.project_id is not None:
        project_service.get_project(db, payload.project_id, data_scope=data_scope)
    password = payload.svn_password.get_secret_value() if payload.svn_password else None
    repository = CodeRepository(
        **payload.model_dump(exclude={"svn_password"}),
        last_synced_revision=0,
        svn_password_encrypted=encrypt_svn_password(password) if password else None,
    )
    db.add(repository)
    db.commit()
    db.refresh(repository)
    return repository


def update_repository(
    db: Session,
    repository: CodeRepository,
    payload: RepositoryUpdate,
    data_scope: DataScope | None = None,
) -> CodeRepository:
    if repository.sync_status == "running":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库正在拉取，请完成后再修改")

    fields_set = payload.model_fields_set
    data = payload.model_dump(exclude_unset=True, exclude={"svn_password", "clear_svn_password"})
    if name := data.get("name"):
        existing = db.execute(
            select(CodeRepository.id).where(
                CodeRepository.name == name,
                CodeRepository.id != repository.id,
            )
        ).scalar_one_or_none()
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库名称已存在")
    if project_id := data.get("project_id"):
        project_service.get_project(db, project_id, data_scope=data_scope)
    if "svn_url" in data and data["svn_url"] != repository.svn_url:
        has_commits = db.execute(
            select(CodeCommit.id).where(CodeCommit.repository_id == repository.id).limit(1)
        ).scalar_one_or_none()
        if has_commits is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="仓库已有提交记录，不能修改 SVN 地址；请新建仓库后重新拉取",
            )
        repository.last_synced_revision = 0
        repository.last_synced_at = None
        repository.last_error = None
        _reset_sync_progress(repository)
    for field_name, value in data.items():
        setattr(repository, field_name, value)
    if payload.clear_svn_password:
        repository.svn_password_encrypted = None
    elif "svn_password" in fields_set and payload.svn_password:
        repository.svn_password_encrypted = encrypt_svn_password(payload.svn_password.get_secret_value())
    db.commit()
    db.refresh(repository)
    return repository


def delete_repository(db: Session, repository: CodeRepository) -> None:
    """删除仓库配置和提交事实；台账记录本身不受影响。"""
    if repository.sync_status == "running":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库正在拉取，请完成后再删除")
    db.delete(repository)
    db.commit()


def ingest_revision(
    db: Session,
    repository: CodeRepository,
    payload: SvnRevisionData,
    actor: User,
) -> tuple[CodeCommit, list[Item], bool]:
    """把一条 SVN revision 幂等写入，并把 TH 引用回写到台账时间线。"""
    existing = db.execute(
        select(CodeCommit).where(
            CodeCommit.repository_id == repository.id,
            CodeCommit.revision == payload.revision,
        )
    ).scalar_one_or_none()
    if existing is not None:
        repository.last_synced_revision = max(repository.last_synced_revision, payload.revision)
        repository.last_synced_at = utcnow()
        db.commit()
        return existing, list(existing.items), True

    paths = _included_paths(repository, payload)
    line_stats_complete = bool(paths) and all(
        path.binary or (path.added_lines is not None and path.deleted_lines is not None) for path in paths
    )
    commit = CodeCommit(
        repository_id=repository.id,
        revision=payload.revision,
        author_name=payload.author,
        committed_at=_to_utc_naive(payload.committed_at),
        message=payload.message.strip(),
        changed_files=len(paths),
        added_lines=sum(path.added_lines or 0 for path in paths if not path.binary),
        deleted_lines=sum(path.deleted_lines or 0 for path in paths if not path.binary),
        binary_files=sum(1 for path in paths if path.binary),
        changed_paths=[path.model_dump() for path in paths],
        stats_complete=payload.stats_complete if payload.stats_complete is not None else line_stats_complete,
    )

    linked = collect_referenced_items(db, payload.message)
    summary = payload.message.splitlines()[0][:200] if payload.message else "无提交说明"
    occurred_at = utcnow()
    for item in linked:
        commit.items.append(item)
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=LogKind.EXTERNAL,
                body=f"SVN 提交 r{payload.revision}（{payload.author}）：{summary}",
                meta={
                    "provider": "svn",
                    "repository_id": repository.id,
                    "revision": payload.revision,
                },
                occurred_at=occurred_at,
            )
        )
        item.last_activity_at = occurred_at

    db.add(commit)
    repository.last_synced_revision = max(repository.last_synced_revision, payload.revision)
    repository.last_synced_at = utcnow()
    repository.last_error = None
    db.commit()
    db.refresh(commit)
    return commit, linked, False


def start_repository_sync(db: Session, repository: CodeRepository) -> RepositorySyncOut:
    """锁定仓库并创建异步拉取任务状态。"""
    if not repository.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库已停用，请先启用后再拉取")
    if not repository.svn_url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库未配置 SVN 地址")
    if repository.svn_password_encrypted and not repository.svn_username:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先填写 SVN 账号")

    db.execute(
        select(CodeRepository.id).where(CodeRepository.id == repository.id).with_for_update()
    ).scalar_one()
    db.refresh(repository)
    if repository.sync_status == "running":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="仓库正在拉取，请等待当前任务完成")

    repository.sync_status = "running"
    repository.sync_target_revision = 0
    repository.sync_total_revisions = 0
    repository.sync_processed_revisions = 0
    repository.sync_imported = 0
    repository.sync_duplicates = 0
    repository.sync_linked_items = 0
    repository.sync_started_at = utcnow()
    repository.sync_finished_at = None
    repository.sync_message = "正在连接 SVN，读取 HEAD..."
    repository.last_error = None
    db.commit()
    db.refresh(repository)
    return repository_sync_out(repository)


def execute_repository_sync(db: Session, repository: CodeRepository, actor: User) -> None:
    """在后台连续拉取到当前 HEAD，并在每个内部小批次后更新进度。"""
    initial_last_revision = repository.last_synced_revision
    try:
        password = decrypt_svn_password(repository.svn_password_encrypted)
        if repository.svn_password_encrypted and password is None:
            raise svn_service.SvnSyncError("已保存的 SVN 密码无法解密，请编辑仓库重新保存密码")

        head_revision = svn_service.fetch_head_revision(
            repository.svn_url,
            username=repository.svn_username,
            password=password,
        )
        if head_revision <= initial_last_revision:
            repository.sync_target_revision = head_revision
            repository.sync_total_revisions = 0
            repository.sync_processed_revisions = 0
            repository.sync_status = "success"
            repository.sync_finished_at = utcnow()
            repository.sync_message = f"已是最新版本 r{head_revision}"
            repository.last_synced_at = utcnow()
            repository.last_error = None
            db.commit()
            return

        total_revisions = head_revision - initial_last_revision
        repository.sync_target_revision = head_revision
        repository.sync_total_revisions = total_revisions
        repository.sync_processed_revisions = 0
        repository.sync_message = f"准备拉取 r{initial_last_revision + 1} 至 r{head_revision}"
        db.commit()

        next_revision = initial_last_revision + 1
        batch_size = max(settings.svn_sync_batch_size, 1)
        while next_revision <= head_revision:
            end_revision = min(head_revision, next_revision + batch_size - 1)
            revisions = svn_service.fetch_revisions(
                repository.svn_url,
                start_revision=next_revision,
                end_revision=end_revision,
                username=repository.svn_username,
                password=password,
            )
            for revision in sorted(revisions, key=lambda item: item.revision):
                if not next_revision <= revision.revision <= end_revision:
                    continue
                _, linked, duplicate = ingest_revision(db, repository, revision, actor)
                if duplicate:
                    repository.sync_duplicates += 1
                else:
                    repository.sync_imported += 1
                repository.sync_linked_items += len(linked)

            repository.last_synced_revision = max(repository.last_synced_revision, end_revision)
            repository.last_synced_at = utcnow()
            repository.sync_processed_revisions = min(
                total_revisions,
                repository.last_synced_revision - initial_last_revision,
            )
            repository.sync_message = f"已处理 r{repository.last_synced_revision} / r{head_revision}"
            db.commit()
            next_revision = end_revision + 1

        repository.sync_status = "success"
        repository.sync_finished_at = utcnow()
        repository.last_error = None
        repository.sync_message = (
            f"拉取完成：导入 {repository.sync_imported} 条，"
            f"跳过 {repository.sync_duplicates} 条，关联 {repository.sync_linked_items} 条台账记录"
        )
        db.commit()
    except (svn_service.SvnSyncError, HTTPException) as exc:
        message = _sync_error_message(exc)
        _finish_sync_failure(db, repository.id, message, initial_last_revision)
    except Exception:
        logger.exception("SVN 仓库同步任务异常：repository_id=%s", repository.id)
        _finish_sync_failure(db, repository.id, "SVN 拉取失败，请检查后端日志", initial_last_revision)


def repository_sync_out(repository: CodeRepository) -> RepositorySyncOut:
    """把仓库上的拉取状态映射成前端轮询结构。"""
    return RepositorySyncOut(
        repository_id=repository.id,
        status=repository.sync_status,
        target_revision=repository.sync_target_revision,
        total_revisions=repository.sync_total_revisions,
        processed_revisions=repository.sync_processed_revisions,
        imported=repository.sync_imported,
        duplicates=repository.sync_duplicates,
        linked_items=repository.sync_linked_items,
        last_synced_revision=repository.last_synced_revision,
        last_synced_at=repository.last_synced_at,
        started_at=repository.sync_started_at,
        finished_at=repository.sync_finished_at,
        message=repository.sync_message,
        error=repository.last_error,
    )


def list_commits(
    db: Session,
    *,
    data_scope: DataScope | None = None,
    repository_id: int | None = None,
    project_id: int | None = None,
    keyword: str | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[CodeCommit], int]:
    stmt = apply_commit_scope(select(CodeCommit), data_scope)
    if project_id is not None:
        stmt = stmt.where(CodeCommit.repository_id.in_(_repository_ids_for_project(project_id)))
    if repository_id is not None:
        stmt = stmt.where(CodeCommit.repository_id == repository_id)
    if keyword:
        stmt = stmt.where(CodeCommit.message.ilike(f"%{keyword.strip()}%"))
    if start_at is not None:
        stmt = stmt.where(CodeCommit.committed_at >= start_at)
    if end_at is not None:
        stmt = stmt.where(CodeCommit.committed_at <= end_at)

    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(db.execute(count_stmt).scalar_one())
    rows = list(
        db.execute(
            stmt.options(selectinload(CodeCommit.items))
            .order_by(CodeCommit.committed_at.desc(), CodeCommit.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        .unique()
        .scalars()
    )
    return rows, total


def build_commit_detail(commit: CodeCommit) -> CodeCommitDetailOut:
    """组装提交详情，并按需读取该 revision 的代码 diff。"""
    diff, diff_truncated, diff_error = _load_commit_diff(commit)
    return CodeCommitDetailOut(
        **CodeCommitOut.model_validate(commit).model_dump(),
        changed_paths=[
            SvnPathData.model_validate(path) for path in (commit.changed_paths or [])
        ],
        diff=diff,
        diff_truncated=diff_truncated,
        diff_error=diff_error,
    )


def _load_commit_diff(commit: CodeCommit) -> tuple[str | None, bool, str | None]:
    repository = commit.repository
    if repository is None or not repository.svn_url:
        return None, False, "仓库未配置 SVN 地址，无法读取代码差异"

    try:
        password = decrypt_svn_password(repository.svn_password_encrypted)
        if repository.svn_password_encrypted and password is None:
            raise svn_service.SvnSyncError("已保存的 SVN 密码无法解密，请编辑仓库重新保存密码")
        diff, truncated = svn_service.fetch_revision_diff(
            repository.svn_url,
            commit.revision,
            username=repository.svn_username,
            password=password,
        )
    except svn_service.SvnSyncError as exc:
        return None, False, str(exc)
    except Exception:
        logger.exception("读取 SVN 提交差异失败：commit_id=%s", commit.id)
        return None, False, "读取代码差异失败，请检查后端日志"

    if not diff.strip():
        return None, False, "该提交没有可显示的文本差异"
    return diff, truncated, None


def development_stats(
    db: Session,
    *,
    start: date,
    end: date,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
) -> dict:
    """计算周报需要的代码活动和报工事实，不调用大模型。"""
    start_at, _ = local_day_bounds(start)
    _, end_at = local_day_bounds(end)
    stmt: Select = apply_commit_scope(
        select(CodeCommit)
        .where(CodeCommit.committed_at >= start_at, CodeCommit.committed_at <= end_at)
        .options(selectinload(CodeCommit.items)),
        data_scope,
    )
    if project_id is not None:
        stmt = stmt.where(CodeCommit.repository_id.in_(_repository_ids_for_project(project_id)))
    commits = list(db.execute(stmt).unique().scalars())

    linked_item_ids = {item.id for commit in commits for item in commit.items}
    active_users = {commit.author_name for commit in commits}

    worklog_stmt = select(func.coalesce(func.sum(Worklog.days), 0)).where(
        Worklog.work_date >= start,
        Worklog.work_date <= end,
    )
    worklog_stmt = apply_worklog_scope(worklog_stmt, data_scope)
    if project_id is not None:
        worklog_stmt = worklog_stmt.where(Worklog.project_id == project_id)
    worklog_days = Decimal(db.execute(worklog_stmt).scalar_one() or 0)

    return {
        "revisions": len(commits),
        "active_users": len(active_users),
        "changed_files": sum(commit.changed_files for commit in commits),
        "added_lines": sum(commit.added_lines for commit in commits),
        "deleted_lines": sum(commit.deleted_lines for commit in commits),
        "binary_files": sum(commit.binary_files for commit in commits),
        "linked_items": len(linked_item_ids),
        "worklog_days": float(round(worklog_days, 2)),
    }


def commit_descriptions(commits: Sequence[CodeCommit], limit: int = 20) -> list[str]:
    """把提交整理为周报里可读的一行一条。"""
    return [
        f"{commit.revision_label}（{commit.author_name}）："
        f"{commit.message.splitlines()[0][:160] or '无提交说明'}"
        for commit in commits[:limit]
    ]


def fetch_commits_for_report(
    db: Session,
    *,
    start: date,
    end: date,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
    limit: int = 20,
) -> list[CodeCommit]:
    start_at, _ = local_day_bounds(start)
    _, end_at = local_day_bounds(end)
    stmt = apply_commit_scope(
        select(CodeCommit).where(CodeCommit.committed_at >= start_at, CodeCommit.committed_at <= end_at),
        data_scope,
    )
    if project_id is not None:
        stmt = stmt.where(CodeCommit.repository_id.in_(_repository_ids_for_project(project_id)))
    return list(
        db.execute(
            stmt.order_by(CodeCommit.committed_at.desc(), CodeCommit.id.desc()).limit(limit)
        ).scalars()
    )


def _repository_ids_for_project(project_id: int):
    """按项目过滤提交时用子查询，避免和 `CodeCommit.repository` 的 joined eager load 冲突。"""
    return select(CodeRepository.id).where(CodeRepository.project_id == project_id)


def _included_paths(repository: CodeRepository, payload: SvnRevisionData):
    include_paths = _normalized_paths(repository.include_paths)
    exclude_paths = _normalized_paths(repository.exclude_paths)
    result = []
    for path in payload.paths:
        normalized_path = path.path.strip()
        if include_paths and not _matches_prefix(normalized_path, include_paths):
            continue
        if _matches_prefix(normalized_path, exclude_paths):
            continue
        result.append(path)
    return result


def _matches_prefix(path: str, prefixes: list[str]) -> bool:
    """按目录匹配前缀：`/trunk/src` 不该命中 `/trunk/src2/x`。"""
    return any(path == prefix or path.startswith(f"{prefix}/") for prefix in prefixes)


def _normalized_paths(paths: list | None) -> list[str]:
    """路径规则统一去掉首尾空白和结尾斜杠，避免 `/trunk/src` 与 `/trunk/src/` 两种写法口径不一致。"""
    normalized = [str(path).strip().rstrip("/") for path in (paths or [])]
    return [path for path in normalized if path]


def _to_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(UTC).replace(tzinfo=None)


def _ensure_unique(db: Session, name: str) -> None:
    if db.execute(select(CodeRepository.id).where(CodeRepository.name == name)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库名称已存在")


def _reset_sync_progress(repository: CodeRepository) -> None:
    repository.sync_status = "idle"
    repository.sync_target_revision = 0
    repository.sync_total_revisions = 0
    repository.sync_processed_revisions = 0
    repository.sync_imported = 0
    repository.sync_duplicates = 0
    repository.sync_linked_items = 0
    repository.sync_started_at = None
    repository.sync_finished_at = None
    repository.sync_message = None


def _finish_sync_failure(
    db: Session,
    repository_id: int,
    message: str,
    initial_last_revision: int,
) -> None:
    """把后台任务异常落成可轮询的失败状态，保留已经提交成功的前序 revision。"""
    db.rollback()
    repository = db.get(CodeRepository, repository_id)
    if repository is None:
        return
    repository.sync_status = "failed"
    repository.sync_finished_at = utcnow()
    repository.sync_message = message
    repository.last_error = message
    if repository.sync_target_revision:
        repository.sync_processed_revisions = min(
            repository.sync_total_revisions,
            max(0, repository.last_synced_revision - initial_last_revision),
        )
    db.commit()


def _sync_error_message(exc: svn_service.SvnSyncError | HTTPException) -> str:
    if isinstance(exc, HTTPException):
        return str(exc.detail)
    return str(exc)
