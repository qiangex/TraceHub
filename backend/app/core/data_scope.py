"""角色数据范围解析与应用。"""

from dataclasses import dataclass, field

from sqlalchemy import Select, false, or_, select
from sqlalchemy.orm import Session

from app.models import CodeCommit, CodeRepository, Dept, Item, LibraryDocument, Project, User, Worklog

SCOPE_ALL = "1"
SCOPE_CUSTOM = "2"
SCOPE_DEPT = "3"
SCOPE_DEPT_AND_CHILDREN = "4"
SCOPE_SELF = "5"
SCOPE_DEPT_AND_CHILDREN_OR_SELF = "6"


@dataclass(frozen=True)
class DataScope:
    """当前用户可访问的业务数据范围。

    部门范围直接匹配业务主表的 ``dept_id``，不随人员调岗改变历史数据归属。
    """

    unrestricted: bool = False
    dept_ids: frozenset[int] = field(default_factory=frozenset)
    user_id: int | None = None
    include_self: bool = False


def resolve_data_scope(db: Session, user: User) -> DataScope:
    """合并用户所有启用角色的数据范围，多角色取并集。"""
    roles = [role for role in user.roles if role.status == "0"]
    if not roles:
        return DataScope(user_id=user.id)
    if any(role.data_scope == SCOPE_ALL for role in roles):
        return DataScope(unrestricted=True, user_id=user.id)

    dept_rows = list(db.execute(select(Dept.id, Dept.parent_id)).all())
    children: dict[int | None, list[int]] = {}
    for dept_id, parent_id in dept_rows:
        children.setdefault(parent_id, []).append(dept_id)

    def descendants(root_ids: set[int]) -> set[int]:
        result = set(root_ids)
        stack = list(root_ids)
        while stack:
            parent_id = stack.pop()
            for child_id in children.get(parent_id, []):
                if child_id not in result:
                    result.add(child_id)
                    stack.append(child_id)
        return result

    own_dept_ids = {user.dept_id} if user.dept_id is not None else set()
    dept_ids: set[int] = set()
    include_self = False

    for role in roles:
        if role.data_scope == SCOPE_SELF:
            include_self = True
        elif role.data_scope == SCOPE_DEPT:
            dept_ids.update(own_dept_ids)
        elif role.data_scope == SCOPE_DEPT_AND_CHILDREN:
            dept_ids.update(descendants(own_dept_ids))
        elif role.data_scope == SCOPE_DEPT_AND_CHILDREN_OR_SELF:
            dept_ids.update(descendants(own_dept_ids))
            include_self = True
        elif role.data_scope == SCOPE_CUSTOM:
            selected = {dept.id for dept in role.depts if dept.status == "0"}
            dept_ids.update(descendants(selected) if role.dept_check_strictly else selected)

    return DataScope(
        dept_ids=frozenset(dept_ids),
        user_id=user.id,
        include_self=include_self,
    )


def assignable_dept_ids(db: Session, user: User, data_scope: DataScope) -> set[int]:
    """返回当前用户新建业务数据时可选择的归属部门。"""
    active_ids = set(db.execute(select(Dept.id).where(Dept.status == "0")).scalars())
    if data_scope.unrestricted:
        return active_ids

    result = set(data_scope.dept_ids).intersection(active_ids)
    if data_scope.include_self and user.dept_id is not None and user.dept_id in active_ids:
        result.add(user.dept_id)
    if result:
        return result

    if user.dept_id is not None and user.dept_id in active_ids:
        return {user.dept_id}
    return set(
        db.execute(
            select(Dept.id)
            .where(Dept.parent_id.is_(None), Dept.status == "0")
            .order_by(Dept.id)
            .limit(1)
        ).scalars()
    )


def default_business_dept_id(
    db: Session,
    user: User,
    data_scope: DataScope,
    preferred_dept_id: int | None = None,
) -> int | None:
    """按“显式选择、本人部门、可分配部门、根部门”的顺序确定归属部门。"""
    allowed_ids = assignable_dept_ids(db, user, data_scope)
    if preferred_dept_id is not None:
        return preferred_dept_id if preferred_dept_id in allowed_ids else None
    if user.dept_id is not None and user.dept_id in allowed_ids:
        return user.dept_id
    return min(allowed_ids) if allowed_ids else None


def can_access_user(user: User, data_scope: DataScope | None) -> bool:
    if data_scope is None or data_scope.unrestricted:
        return True
    if data_scope.include_self and user.id == data_scope.user_id:
        return True
    return user.dept_id is not None and user.dept_id in data_scope.dept_ids


def can_access_project(project: Project, data_scope: DataScope | None) -> bool:
    if data_scope is None or data_scope.unrestricted:
        return True
    if project.dept_id in data_scope.dept_ids:
        return True
    return data_scope.include_self and project.owner_id == data_scope.user_id


def can_access_item(item: Item, data_scope: DataScope | None) -> bool:
    if data_scope is None or data_scope.unrestricted:
        return True
    if item.dept_id in data_scope.dept_ids:
        return True
    return data_scope.include_self and bool(
        {item.reporter_id, item.assignee_id}.intersection({data_scope.user_id})
    )


def can_access_worklog(worklog: Worklog, data_scope: DataScope | None) -> bool:
    if data_scope is None or data_scope.unrestricted:
        return True
    if worklog.dept_id in data_scope.dept_ids:
        return True
    return data_scope.include_self and worklog.user_id == data_scope.user_id


def _scope_filter(*conditions):
    return conditions[0] if len(conditions) == 1 else or_(*conditions)


def apply_item_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """按记录归属部门，或提出人/负责人本人过滤。"""
    if data_scope is None or data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(Item.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(Item.reporter_id == data_scope.user_id)
        conditions.append(Item.assignee_id == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(_scope_filter(*conditions))


def apply_worklog_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """按工时归属部门，或报工人本人过滤。"""
    if data_scope is None or data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(Worklog.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(Worklog.user_id == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(_scope_filter(*conditions))


def apply_project_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """按项目归属部门，或负责人本人过滤。"""
    if data_scope is None or data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(Project.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(Project.owner_id == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(_scope_filter(*conditions))


def apply_library_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """资料跟随所属部门；本人上传的资料在“仅本人”范围下仍可见。"""
    if data_scope is None or data_scope.unrestricted:
        return stmt

    conditions = []
    if data_scope.dept_ids:
        conditions.append(LibraryDocument.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(LibraryDocument.uploader_id == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(_scope_filter(*conditions))


def apply_repository_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """代码仓库跟随所属项目的数据范围；未绑定项目的仓库只对全量范围可见。"""
    if data_scope is None or data_scope.unrestricted:
        return stmt

    stmt = stmt.outerjoin(Project, CodeRepository.project_id == Project.id)
    conditions = []
    if data_scope.dept_ids:
        conditions.append(Project.dept_id.in_(data_scope.dept_ids))
    if data_scope.include_self and data_scope.user_id is not None:
        conditions.append(Project.owner_id == data_scope.user_id)
    if not conditions:
        return stmt.where(false())
    return stmt.where(_scope_filter(*conditions))


def apply_commit_scope(stmt: Select, data_scope: DataScope | None) -> Select:
    """提交跟随所属仓库项目的部门或负责人范围。

    用仓库 ID 子查询而不是直接 join：`CodeCommit.repository` 是 joined eager load，
    这里再 join 一次会让同一条查询里出现两个 `code_repositories`。
    """
    if data_scope is None or data_scope.unrestricted:
        return stmt

    repository_ids = apply_repository_scope(select(CodeRepository.id), data_scope)
    return stmt.where(CodeCommit.repository_id.in_(repository_ids))
