"""记录写入：创建、编辑、批量操作、状态流转与回收站。"""

from dataclasses import dataclass, field

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.data_scope import DataScope, apply_item_scope
from app.db.base import utcnow
from app.models import Dept, Item, Project, Tag, UpdateLog, UpdateLogKind, User
from app.models.enums import ITEM_CLOSED_STATUSES, ITEM_PRIORITY_LABELS, ITEM_STATUS_LABELS, ITEM_TYPE_LABELS
from app.schemas.ledger.item import ItemBatchUpdateRequest, ItemCreate, ItemUpdate
from app.services.ledger import attachment as attachment_service
from app.services.ledger.item.ownership import (
    ensure_assignee,
    ensure_project,
    resolve_item_dept_id,
    validate_dept_id,
)


def _resolve_tags(db: Session, tag_ids: list[int]) -> list[Tag]:
    """校验标签编号并返回标签实体。"""
    if not tag_ids:
        return []
    tags = list(db.execute(select(Tag).where(Tag.id.in_(tag_ids))).scalars())
    missing = set(tag_ids) - {tag.id for tag in tags}
    if missing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"标签不存在: {sorted(missing)}")
    return tags


def create_item(
    db: Session,
    payload: ItemCreate,
    actor: User,
    data_scope: DataScope | None = None,
    *,
    commit: bool = True,
) -> Item:
    """新建记录并写入创建日志。"""
    project = ensure_project(db, payload.project_id, data_scope=data_scope)
    reporter = ensure_assignee(db, payload.reporter_id, data_scope=data_scope) if payload.reporter_id else actor
    ensure_assignee(db, payload.assignee_id, data_scope=data_scope)
    dept_id = resolve_item_dept_id(
        db,
        actor,
        data_scope,
        payload.dept_id,
        project=project,
        reporter=reporter,
    )

    data = payload.model_dump(exclude={"tag_ids", "dept_id"})
    item = Item(**data)
    item.dept_id = dept_id
    if item.reporter_id is None:
        item.reporter_id = actor.id
    item.last_activity_at = utcnow()
    if item.status in ITEM_CLOSED_STATUSES:
        item.completed_at = utcnow()
    item.tags = _resolve_tags(db, payload.tag_ids)

    db.add(item)
    db.flush()

    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=UpdateLogKind.SYSTEM,
            body=f"创建了记录 {item.code}",
            occurred_at=item.created_at,
        )
    )
    if commit:
        db.commit()
    else:
        db.flush()
    db.refresh(item)
    return item


TRACKED_FIELDS = (
    "title",
    "type",
    "description",
    "project_id",
    "dept_id",
    "source",
    "raw_text",
    "reporter_id",
    "assignee_id",
    "priority",
    "due_date",
    "estimated_days",
)

# 字段变更写进时间线时用中文名，避免时间线上出现一排英文字段名
FIELD_LABELS = {
    "title": "标题",
    "type": "类型",
    "description": "描述",
    "project_id": "项目",
    "dept_id": "归属部门",
    "source": "来源",
    "raw_text": "原文",
    "reporter_id": "提出人",
    "assignee_id": "负责人",
    "priority": "优先级",
    "due_date": "截止日期",
    "estimated_days": "估点",
    "status": "状态",
    "tags": "标签",
}


def _field_names(fields: list[str]) -> list[str]:
    """返回本次更新实际变化的字段。"""
    return [FIELD_LABELS.get(name, name) for name in fields]


AUDIT_TEXT_LIMIT = 200


@dataclass
class _AuditLookups:
    """字段变更展示所需的关联名称，按本次变更涉及的 ID 一次取回。"""

    projects: dict[int, str] = field(default_factory=dict)
    users: dict[int, str] = field(default_factory=dict)
    depts: dict[int, str] = field(default_factory=dict)


def _collect_audit_references(
    changes: list[tuple[str, object, object]],
) -> tuple[set[int], set[int], set[int]]:
    """收集变更前后引用到的项目、人员、部门 ID。"""
    project_ids: set[int] = set()
    user_ids: set[int] = set()
    dept_ids: set[int] = set()

    for field_name, before, after in changes:
        for value in (before, after):
            if not isinstance(value, int):
                continue
            if field_name == "project_id":
                project_ids.add(value)
            elif field_name in {"assignee_id", "reporter_id"}:
                user_ids.add(value)
            elif field_name == "dept_id":
                dept_ids.add(value)

    return project_ids, user_ids, dept_ids


def _load_audit_lookups(
    db: Session,
    project_ids: set[int],
    user_ids: set[int],
    dept_ids: set[int],
) -> _AuditLookups:
    """批量加载审计文本需要的名称，避免每个字段单独 db.get。"""
    return _AuditLookups(
        projects=(
            dict(db.execute(select(Project.id, Project.name).where(Project.id.in_(project_ids))).all())
            if project_ids
            else {}
        ),
        users=(
            dict(db.execute(select(User.id, User.display_name).where(User.id.in_(user_ids))).all())
            if user_ids
            else {}
        ),
        depts=(
            dict(db.execute(select(Dept.id, Dept.dept_name).where(Dept.id.in_(dept_ids))).all())
            if dept_ids
            else {}
        ),
    )


def _audit_value(field_name: str, value: object, lookups: _AuditLookups) -> tuple[str | None, bool]:
    """把字段值转成时间线可读的文本；长文本只保留开头，避免审计日志无限增长。"""
    if value is None or value == "" or value == []:
        return None, False
    if field_name == "project_id":
        project_name = lookups.projects.get(value) if isinstance(value, int) else None
        return (project_name or f"#{value}"), False
    if field_name in {"assignee_id", "reporter_id"}:
        user_name = lookups.users.get(value) if isinstance(value, int) else None
        return (user_name or f"#{value}"), False
    if field_name == "dept_id":
        dept_name = lookups.depts.get(value) if isinstance(value, int) else None
        return (dept_name or f"#{value}"), False
    if field_name == "status":
        return ITEM_STATUS_LABELS.get(value, str(value)), False
    if field_name == "type":
        return ITEM_TYPE_LABELS.get(value, str(value)), False
    if field_name == "priority":
        return ITEM_PRIORITY_LABELS.get(value, str(value)), False
    if field_name == "due_date":
        return value.isoformat() if hasattr(value, "isoformat") else str(value), False
    if field_name == "estimated_days":
        return f"{float(value):g}", False
    if field_name == "tags":
        names = [tag.name if hasattr(tag, "name") else str(tag) for tag in value]
        text = "、".join(names)
    else:
        text = str(value)
    if len(text) > AUDIT_TEXT_LIMIT:
        return text[:AUDIT_TEXT_LIMIT] + "…", True
    return text, False


def _append_audit_change(
    lookups: _AuditLookups,
    details: list[dict],
    field_name: str,
    before: object,
    after: object,
) -> None:
    """记录一个字段的旧值和新值；字段名同时保留中文标签，前端不用再维护一份映射。"""
    old_value, old_truncated = _audit_value(field_name, before, lookups)
    new_value, new_truncated = _audit_value(field_name, after, lookups)
    details.append(
        {
            "field": field_name,
            "label": FIELD_LABELS.get(field_name, field_name),
            "from": old_value,
            "to": new_value,
            "truncated": old_truncated or new_truncated,
        }
    )


def update_item(
    db: Session,
    item: Item,
    payload: ItemUpdate,
    actor: User,
    data_scope: DataScope | None = None,
) -> Item:
    """更新记录字段并把每个变化写入时间线。"""
    changes: list[str] = []
    details: list[dict] = []
    data = payload.model_dump(exclude_unset=True, exclude={"tag_ids", "status"})

    project = None
    if "project_id" in data:
        project = ensure_project(db, data["project_id"], data_scope=data_scope)
    if "assignee_id" in data:
        ensure_assignee(db, data["assignee_id"], data_scope=data_scope)
    if "reporter_id" in data:
        ensure_assignee(db, data["reporter_id"], data_scope=data_scope)
    if "dept_id" in data:
        data["dept_id"] = validate_dept_id(db, data["dept_id"], actor, data_scope)
    elif project is not None:
        data["dept_id"] = validate_dept_id(db, project.dept_id, actor, data_scope)

    field_changes = [
        (field_name, getattr(item, field_name), data[field_name])
        for field_name in TRACKED_FIELDS
        if field_name in data and getattr(item, field_name) != data[field_name]
    ]
    project_ids, user_ids, dept_ids = _collect_audit_references(field_changes)
    lookups = _load_audit_lookups(db, project_ids, user_ids, dept_ids)
    for field_name, before, after in field_changes:
        changes.append(field_name)
        _append_audit_change(lookups, details, field_name, before, after)
        setattr(item, field_name, after)

    if payload.tag_ids is not None:
        tags = _resolve_tags(db, payload.tag_ids)
        old_tags = [tag.name for tag in item.tags]
        new_tags = [tag.name for tag in tags]
        if set(old_tags) != set(new_tags):
            item.tags = tags
            changes.append("tags")
            _append_audit_change(lookups, details, "tags", old_tags, new_tags)

    if payload.status is not None and payload.status != item.status:
        changes.append("status")
        _append_audit_change(lookups, details, "status", item.status, payload.status)
        _apply_status(item, payload.status)

    if changes:
        item.last_activity_at = utcnow()
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=UpdateLogKind.FIELD_CHANGE,
                body=f"更新了字段：{', '.join(_field_names(changes))}",
                meta={"fields": changes, "changes": details},
                occurred_at=item.last_activity_at,
            )
        )
    db.commit()
    db.refresh(item)
    return item


def _apply_status(item: Item, new_status: str) -> None:
    """应用状态流转并维护完成时间。"""
    item.status = new_status
    if new_status in ITEM_CLOSED_STATUSES:
        item.completed_at = utcnow()
    else:
        item.completed_at = None


def batch_update(
    db: Session,
    item_ids: list[int],
    payload: ItemBatchUpdateRequest,
    actor: User,
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """批量改状态 / 改项目 / 改负责人 / 加减标签。

    每条记录各写一条字段变更日志，保证批量操作也能在时间线上追溯。
    返回 (改动条数, 不存在的 ID)。
    """
    project = ensure_project(db, payload.project_id, data_scope=data_scope)
    project_dept_id = validate_dept_id(db, project.dept_id, actor, data_scope) if project else None
    ensure_assignee(db, payload.assignee_id, data_scope=data_scope)
    add_tags = _resolve_tags(db, payload.add_tag_ids)
    remove_tag_ids = set(payload.remove_tag_ids)
    if remove_tag_ids:
        _resolve_tags(db, list(remove_tag_ids))  # 校验存在性，结果不用

    unique_ids = list(dict.fromkeys(item_ids))
    stmt = apply_item_scope(
        select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_(None)),
        data_scope,
    )
    found = list(
        db.execute(stmt.options(selectinload(Item.tags)))
        .unique()
        .scalars()
    )
    missing = sorted(set(unique_ids) - {item.id for item in found})

    audit_candidates: list[tuple[str, object, object]] = []
    for item in found:
        if project is not None:
            if item.project_id != payload.project_id:
                audit_candidates.append(("project_id", item.project_id, payload.project_id))
            if project_dept_id is not None and item.dept_id != project_dept_id:
                audit_candidates.append(("dept_id", item.dept_id, project_dept_id))
        if payload.clear_assignee and item.assignee_id is not None:
            audit_candidates.append(("assignee_id", item.assignee_id, None))
        elif payload.assignee_id is not None and item.assignee_id != payload.assignee_id:
            audit_candidates.append(("assignee_id", item.assignee_id, payload.assignee_id))
    project_ids, user_ids, dept_ids = _collect_audit_references(audit_candidates)
    lookups = _load_audit_lookups(db, project_ids, user_ids, dept_ids)

    now = utcnow()
    updated = 0
    for item in found:
        changes: list[str] = []
        details: list[dict] = []
        tags_before = [tag.name for tag in item.tags]

        if payload.status is not None and payload.status != item.status:
            _append_audit_change(lookups, details, "status", item.status, payload.status)
            _apply_status(item, payload.status)
            changes.append("status")

        if project is not None:
            if item.project_id != payload.project_id:
                _append_audit_change(lookups, details, "project_id", item.project_id, payload.project_id)
                item.project_id = payload.project_id
                changes.append("project_id")
            if project_dept_id is not None and item.dept_id != project_dept_id:
                _append_audit_change(lookups, details, "dept_id", item.dept_id, project_dept_id)
                item.dept_id = project_dept_id
                changes.append("dept_id")

        if payload.clear_assignee and item.assignee_id is not None:
            _append_audit_change(lookups, details, "assignee_id", item.assignee_id, None)
            item.assignee_id = None
            changes.append("assignee_id")
        elif payload.assignee_id is not None and item.assignee_id != payload.assignee_id:
            _append_audit_change(lookups, details, "assignee_id", item.assignee_id, payload.assignee_id)
            item.assignee_id = payload.assignee_id
            changes.append("assignee_id")

        if add_tags:
            existing_ids = {tag.id for tag in item.tags}
            for tag in add_tags:
                if tag.id not in existing_ids:
                    item.tags.append(tag)
            if len({tag.id for tag in item.tags}) != len(existing_ids):
                changes.append("tags")

        if remove_tag_ids:
            before = len(item.tags)
            item.tags = [tag for tag in item.tags if tag.id not in remove_tag_ids]
            if len(item.tags) != before:
                changes.append("tags")

        if not changes:
            continue

        if "tags" in changes:
            _append_audit_change(lookups, details, "tags", tags_before, [tag.name for tag in item.tags])

        item.last_activity_at = now
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=UpdateLogKind.FIELD_CHANGE,
                body=f"批量更新了字段：{', '.join(_field_names(list(dict.fromkeys(changes))))}",
                meta={
                    "fields": list(dict.fromkeys(changes)),
                    "changes": details,
                    "batch": True,
                },
                occurred_at=now,
            )
        )
        updated += 1

    db.commit()
    return updated, missing


def batch_soft_delete(
    db: Session,
    item_ids: list[int],
    actor: User,
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """批量移入回收站，返回 (删除条数, 不存在或无权访问的 ID)。"""
    unique_ids = list(dict.fromkeys(item_ids))
    stmt = apply_item_scope(
        select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_(None)),
        data_scope,
    )
    found = list(db.execute(stmt).unique().scalars())
    missing = sorted(set(unique_ids) - {item.id for item in found})

    now = utcnow()
    for item in found:
        item.deleted_at = now
        db.add(
            UpdateLog(
                item_id=item.id,
                author_id=actor.id,
                kind=UpdateLogKind.SYSTEM,
                body="记录移入回收站",
                occurred_at=now,
            )
        )
    db.commit()
    return len(found), missing


def purge_items(
    db: Session,
    item_ids: list[int],
    purge_all: bool,
    data_scope: DataScope | None = None,
) -> tuple[int, list[int]]:
    """只从回收站彻底删除记录，返回 (删除条数, 不存在或不在回收站的 ID)。"""
    if not purge_all and not item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请选择要彻底删除的记录，或确认清空回收站",
        )
    if purge_all and item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能同时指定记录和清空回收站",
        )

    unique_ids = list(dict.fromkeys(item_ids))
    if purge_all:
        stmt = apply_item_scope(select(Item).where(Item.deleted_at.is_not(None)), data_scope)
    else:
        stmt = apply_item_scope(
            select(Item).where(Item.id.in_(unique_ids), Item.deleted_at.is_not(None)),
            data_scope,
        )

    # 与恢复竞争同一行锁。等待锁后 PostgreSQL 会重新检查回收站条件。
    stmt = stmt.order_by(Item.id).with_for_update(of=Item).execution_options(populate_existing=True)
    items = list(db.execute(stmt).unique().scalars())
    deleted_ids = [item.id for item in items]
    missing = sorted(set(unique_ids) - set(deleted_ids)) if not purge_all else []

    for item in items:
        db.delete(item)
    db.commit()
    attachment_service.delete_item_storage(deleted_ids)
    return len(items), missing


def change_status(
    db: Session,
    item: Item,
    new_status: str,
    actor: User,
    note: str | None = None,
) -> Item:
    """改状态并留痕。"""
    if new_status == item.status:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="状态未发生变化")

    previous = item.status
    _apply_status(item, new_status)
    item.last_activity_at = utcnow()

    label_from = ITEM_STATUS_LABELS.get(previous, previous)
    label_to = ITEM_STATUS_LABELS.get(new_status, new_status)
    body = note or f"状态从「{label_from}」变更为「{label_to}」"

    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=UpdateLogKind.STATUS_CHANGE,
            body=body,
            meta={"from": previous, "to": new_status},
            occurred_at=item.last_activity_at,
        )
    )
    db.commit()
    db.refresh(item)
    return item


def add_log(
    db: Session,
    item: Item,
    body: str,
    actor: User | None,
    kind: str = UpdateLogKind.COMMENT,
    *,
    commit: bool = True,
) -> UpdateLog:
    """追加一条时间线日志，并推进记录最后活动时间。"""
    log = UpdateLog(
        item_id=item.id,
        author_id=actor.id if actor else None,
        kind=kind,
        body=body,
        occurred_at=utcnow(),
    )
    item.last_activity_at = log.occurred_at
    db.add(log)
    if commit:
        db.commit()
    else:
        db.flush()
    db.refresh(log)
    return log


def soft_delete(db: Session, item: Item, actor: User) -> None:
    """把单条记录移入回收站。"""
    now = utcnow()
    item.deleted_at = now
    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=UpdateLogKind.SYSTEM,
            body="记录移入回收站",
            occurred_at=now,
        )
    )
    db.commit()


def restore(db: Session, item: Item, actor: User) -> Item:
    """从回收站恢复已锁定的记录。"""
    if item.deleted_at is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="记录不在回收站")
    item.deleted_at = None
    now = utcnow()
    db.add(
        UpdateLog(
            item_id=item.id,
            author_id=actor.id,
            kind=UpdateLogKind.SYSTEM,
            body="记录从回收站恢复",
            occurred_at=now,
        )
    )
    db.commit()
    db.refresh(item)
    return item
