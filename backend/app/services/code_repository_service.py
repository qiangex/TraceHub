"""代码仓库、SVN revision 与开发活动统计。"""

from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import (
    DataScope,
    apply_commit_scope,
    apply_repository_scope,
    apply_worklog_scope,
)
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
    RepositoryCreate,
    RepositoryUpdate,
    SvnRevisionIn,
)
from app.services import project_service
from app.services.item_refs import collect_referenced_items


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
    stmt = apply_repository_scope(
        select(CodeRepository).where(CodeRepository.id == repository_id),
        data_scope,
    )
    repository = db.execute(stmt).scalar_one_or_none()
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代码仓库不存在")
    return repository


def create_repository(
    db: Session,
    payload: RepositoryCreate,
    data_scope: DataScope | None = None,
) -> CodeRepository:
    _ensure_unique(db, payload.name, payload.repository_key)
    if payload.project_id is not None:
        project_service.get_project(db, payload.project_id, data_scope=data_scope)
    repository = CodeRepository(**payload.model_dump(), last_synced_revision=0)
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
    data = payload.model_dump(exclude_unset=True)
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
    for field_name, value in data.items():
        setattr(repository, field_name, value)
    db.commit()
    db.refresh(repository)
    return repository


def delete_repository(db: Session, repository: CodeRepository) -> None:
    """删除仓库配置和提交事实；台账记录本身不受影响。"""
    db.delete(repository)
    db.commit()


def record_sync_error(db: Session, repository_key: str, message: str) -> CodeRepository | None:
    """记录一次上报失败，供「同步状态」页定位钩子或网络问题。

    钩子在 SVN 服务器侧执行，失败原因（svnlook 报错、上报被拒、网络不通）
    只能由钩子自己回传；查不到仓库标识时返回 None，由调用方决定怎么提示。
    """
    repository = db.execute(
        select(CodeRepository).where(CodeRepository.repository_key == repository_key.strip().lower())
    ).scalar_one_or_none()
    if repository is None:
        return None
    repository.last_error = message.strip()[:1000] or "上报失败，未提供原因"
    db.commit()
    db.refresh(repository)
    return repository


def ingest_revision(
    db: Session,
    payload: SvnRevisionIn,
    actor: User,
) -> tuple[CodeCommit, list[Item], bool]:
    """把一条 SVN revision 幂等写入，并把 TH 引用回写到台账时间线。"""
    repository = db.execute(
        select(CodeRepository).where(
            CodeRepository.repository_key == payload.repository_key,
            CodeRepository.is_active.is_(True),
        )
    ).scalar_one_or_none()
    if repository is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="仓库标识不存在或已停用")

    existing = db.execute(
        select(CodeCommit).where(
            CodeCommit.repository_id == repository.id,
            CodeCommit.revision == payload.revision,
        )
    ).scalar_one_or_none()
    if existing is not None:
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
                    "repository_key": repository.repository_key,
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


def _included_paths(repository: CodeRepository, payload: SvnRevisionIn):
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


def _ensure_unique(db: Session, name: str, repository_key: str) -> None:
    if db.execute(select(CodeRepository.id).where(CodeRepository.name == name)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库名称已存在")
    if db.execute(
        select(CodeRepository.id).where(CodeRepository.repository_key == repository_key)
    ).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="仓库标识已存在")
