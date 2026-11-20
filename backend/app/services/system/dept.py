"""部门树业务。"""

from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Dept,
    Item,
    LibraryDocument,
    LibraryDraft,
    LibraryImportTask,
    OpsUnit,
    Project,
    User,
    Worklog,
)
from app.schemas.system.dept import DeptBrief, DeptCreate, DeptNode, DeptOut, DeptUpdate


def get_dept(db: Session, dept_id: int) -> Dept:
    """按 ID 读取部门。"""
    dept = db.get(Dept, dept_id)
    if dept is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="部门不存在")
    return dept


def build_dept_tree(
    db: Session,
    keyword: str | None = None,
    dept_status: str | None = None,
) -> list[DeptNode]:
    """返回部门树；搜索时保留命中部门的祖先路径。"""
    all_depts = list(db.execute(select(Dept).order_by(Dept.order_num, Dept.id)).scalars())
    by_id = {dept.id: dept for dept in all_depts}
    matched_ids: set[int] | None = None
    if keyword or dept_status in {"0", "1"}:
        matched_ids = {
            dept.id
            for dept in all_depts
            if (not keyword or keyword.strip().lower() in dept.dept_name.lower())
            and (dept_status not in {"0", "1"} or dept.status == dept_status)
        }
        for dept_id in list(matched_ids):
            current = by_id.get(dept_id)
            while current and current.parent_id and current.parent_id in by_id:
                matched_ids.add(current.parent_id)
                current = by_id[current.parent_id]

    user_counts = dict(
        db.execute(
            select(User.dept_id, func.count(User.id))
            .where(User.dept_id.is_not(None), User.is_active.is_(True))
            .group_by(User.dept_id)
        ).all()
    )
    leader_ids = {dept.leader_id for dept in all_depts if dept.leader_id}
    leader_names = (
        dict(db.execute(select(User.id, User.display_name).where(User.id.in_(leader_ids))).all())
        if leader_ids
        else {}
    )

    children: dict[int | None, list[Dept]] = defaultdict(list)
    for dept in all_depts:
        if matched_ids is None or dept.id in matched_ids:
            children[dept.parent_id].append(dept)

    def make_node(dept: Dept) -> DeptNode:
        """递归构建部门树节点。"""
        base = DeptOut.model_validate(dept).model_copy(
            update={"leader_name": leader_names.get(dept.leader_id)}
        )
        node = DeptNode(**base.model_dump(), user_count=int(user_counts.get(dept.id, 0)))
        node.children = [make_node(child) for child in children.get(dept.id, [])]
        return node

    roots = children.get(None, [])
    if matched_ids is not None:
        roots = [dept for dept in roots if dept.id in matched_ids]
    return [make_node(dept) for dept in roots]


def build_dept_options(db: Session, allowed_ids: set[int] | None = None) -> list[DeptBrief]:
    """构建部门树选项；指定 allowed_ids 时保留这些部门及其祖先路径。"""
    depts = list(
        db.execute(
            select(Dept).order_by(Dept.order_num, Dept.id)
        ).scalars()
    )
    by_id = {dept.id: dept for dept in depts}
    visible_ids = set(by_id) if allowed_ids is None else set(allowed_ids)
    if allowed_ids is not None:
        for dept_id in list(visible_ids):
            current = by_id.get(dept_id)
            while current and current.parent_id and current.parent_id in by_id:
                visible_ids.add(current.parent_id)
                current = by_id[current.parent_id]
    children: dict[int | None, list[Dept]] = defaultdict(list)
    for dept in depts:
        if dept.id not in visible_ids:
            continue
        parent_id = dept.parent_id if dept.parent_id in by_id else None
        children[parent_id].append(dept)

    def make_node(dept: Dept) -> DeptBrief:
        """递归构建部门选项节点。"""
        node = DeptBrief(
            id=dept.id,
            parent_id=dept.parent_id,
            dept_name=dept.dept_name,
            status=dept.status,
        )
        node.children = [make_node(child) for child in children.get(dept.id, [])]
        return node

    return [make_node(dept) for dept in children.get(None, [])]


def create_dept(db: Session, payload: DeptCreate) -> Dept:
    """创建部门。"""
    parent = _get_parent(db, payload.parent_id)
    _ensure_name_available(db, payload.dept_name, payload.parent_id)
    _ensure_leader_exists(db, payload.leader_id)

    dept = Dept(
        **payload.model_dump(),
        ancestors=_ancestors_for(parent),
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    return dept


def update_dept(db: Session, dept: Dept, payload: DeptUpdate) -> Dept:
    """更新部门。"""
    data = payload.model_dump(exclude_unset=True)
    next_parent_id = data.get("parent_id", dept.parent_id)
    parent = _get_parent(db, next_parent_id)
    if parent and (parent.id == dept.id or str(dept.id) in parent.ancestors.split(",")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上级部门不能是当前部门或其子部门")

    next_name = data.get("dept_name", dept.dept_name)
    _ensure_name_available(db, next_name, next_parent_id, exclude_id=dept.id)
    if "leader_id" in data:
        _ensure_leader_exists(db, data["leader_id"])

    old_ancestors = dept.ancestors
    for field_name, value in data.items():
        setattr(dept, field_name, value)
    if "parent_id" in data:
        dept.ancestors = _ancestors_for(parent)
        _update_descendant_ancestors(db, dept.id, old_ancestors, dept.ancestors)

    db.commit()
    db.refresh(dept)
    return dept


def delete_dept(db: Session, dept: Dept) -> None:
    """删除部门。"""
    if db.execute(select(OpsUnit.id).where(OpsUnit.dept_id == dept.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有运维单位，不能删除")
    if db.execute(select(Dept.id).where(Dept.parent_id == dept.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先删除该部门下的子部门")
    if db.execute(select(User.id).where(User.dept_id == dept.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有用户，不能删除")
    if db.execute(select(Project.id).where(Project.dept_id == dept.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有项目，不能删除")
    if db.execute(select(Item.id).where(Item.dept_id == dept.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有记录，不能删除")
    if (
        db.execute(select(Worklog.id).where(Worklog.dept_id == dept.id).limit(1)).scalar_one_or_none()
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有工时记录，不能删除")
    if (
        db.execute(
            select(LibraryDocument.id).where(LibraryDocument.dept_id == dept.id).limit(1)
        ).scalar_one_or_none()
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有资料，不能删除")
    if (
        db.execute(select(LibraryDraft.id).where(LibraryDraft.dept_id == dept.id).limit(1)).scalar_one_or_none()
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有上传暂存，不能删除")
    if (
        db.execute(
            select(LibraryImportTask.id).where(LibraryImportTask.dept_id == dept.id).limit(1)
        ).scalar_one_or_none()
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="该部门下还有导入任务，不能删除")
    db.delete(dept)
    db.commit()


def _get_parent(db: Session, parent_id: int | None) -> Dept | None:
    """读取并校验父部门。"""
    if parent_id is None:
        return None
    return get_dept(db, parent_id)


def _ancestors_for(parent: Dept | None) -> str:
    """生成部门祖先链。"""
    if parent is None:
        return "0"
    return f"{parent.ancestors},{parent.id}"


def _ensure_name_available(
    db: Session,
    dept_name: str,
    parent_id: int | None,
    exclude_id: int | None = None,
) -> None:
    """校验同级部门名称不重复。"""
    stmt = select(Dept.id).where(
        Dept.dept_name == dept_name,
        Dept.parent_id.is_(None) if parent_id is None else Dept.parent_id == parent_id,
    )
    if exclude_id is not None:
        stmt = stmt.where(Dept.id != exclude_id)
    if db.execute(stmt.limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="同级部门名称已存在")


def _ensure_leader_exists(db: Session, leader_id: int | None) -> None:
    """校验负责人账号存在。"""
    if leader_id is not None and db.get(User, leader_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="部门负责人不存在")


def _update_descendant_ancestors(
    db: Session,
    dept_id: int,
    old_ancestors: str,
    new_ancestors: str,
) -> None:
    """部门移动后刷新后代祖先链。"""
    old_prefix = f"{old_ancestors},{dept_id}"
    new_prefix = f"{new_ancestors},{dept_id}"
    descendants = list(
        db.execute(
            select(Dept).where(
                or_(
                    Dept.ancestors == old_prefix,
                    Dept.ancestors.like(f"{old_prefix},%"),
                )
            )
        ).scalars()
    )
    for descendant in descendants:
        descendant.ancestors = f"{new_prefix}{descendant.ancestors[len(old_prefix):]}"
