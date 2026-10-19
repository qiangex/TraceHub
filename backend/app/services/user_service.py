"""用户与角色分配业务。"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.permissions import has_permission
from app.core.security import hash_password, verify_password
from app.db.base import utcnow
from app.models import Dept, Role, User, user_roles
from app.schemas.user import UserCreate, UserUpdate


def list_users(
    db: Session,
    include_inactive: bool = False,
    keyword: str | None = None,
    dept_id: int | None = None,
) -> list[User]:
    stmt = select(User).order_by(User.id)
    if not include_inactive:
        stmt = stmt.where(User.is_active.is_(True))
    if keyword:
        value = f"%{keyword.strip()}%"
        stmt = stmt.where(
            User.username.ilike(value)
            | User.display_name.ilike(value)
            | User.email.ilike(value)
            | User.phone_number.ilike(value)
        )
    if dept_id is not None:
        stmt = stmt.where(User.dept_id == dept_id)
    return list(db.execute(stmt).scalars())


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    return user


def get_by_username(db: Session, username: str) -> User | None:
    return db.execute(select(User).where(User.username == username)).scalar_one_or_none()


def create_user(db: Session, payload: UserCreate) -> User:
    if get_by_username(db, payload.username):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="用户名已存在")
    if payload.email and db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="邮箱已被使用")
    _ensure_dept_exists(db, payload.dept_id)
    roles = _load_roles(db, payload.role_ids)

    data = payload.model_dump(exclude={"password", "role_ids"})
    user = User(**data, hashed_password=hash_password(payload.password))
    user.roles = roles
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# 这些列在库里是 NOT NULL，显式传 null 一律当“不改”，别到 DB 层才炸 500
NON_NULLABLE_FIELDS = ("display_name", "is_active")


def update_user(db: Session, user: User, payload: UserUpdate, actor: User) -> User:
    data = payload.model_dump(exclude_unset=True)
    role_ids = data.pop("role_ids", None)

    if data.get("is_active") is False:
        _ensure_can_deactivate(db, user, actor)

    if password := data.pop("password", None):
        user.hashed_password = hash_password(password)

    if "email" in data:
        email = data.pop("email")
        if email:
            existing = db.execute(select(User).where(User.email == email, User.id != user.id)).scalar_one_or_none()
            if existing:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="邮箱已被使用")
        user.email = email

    if "dept_id" in data:
        _ensure_dept_exists(db, data["dept_id"])

    for field_name, value in data.items():
        if value is None and field_name in NON_NULLABLE_FIELDS:
            continue
        setattr(user, field_name, value)

    if role_ids is not None:
        roles = _load_roles(db, role_ids)
        user.roles = roles

    db.commit()
    db.refresh(user)
    return user


def update_user_as_actor(db: Session, user: User, payload: UserUpdate, actor: User) -> User:
    """管理员可管理用户；普通用户只能维护自己的基础资料。"""
    if not actor.is_admin and not has_permission(db, actor, "system:user:edit"):
        if actor.id != user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能修改自己的信息")
        allowed = {"display_name", "email", "phone_number", "job_title", "remark", "password"}
        payload = UserUpdate.model_validate(payload.model_dump(exclude_unset=True, include=allowed))
    return update_user(db, user, payload, actor)


def delete_user(db: Session, user: User, actor: User) -> None:
    """删除账号；历史记录中的用户外键会由数据库置空。"""
    if actor.id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能删除当前登录的账号")
    if user.is_admin and _count_other_active_admins(db, user.id) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="至少要保留一个启用中的管理员")
    db.delete(user)
    db.commit()


def _ensure_can_deactivate(db: Session, user: User, actor: User) -> None:
    """停用账号的两条硬约束，防的是不小心把所有人锁在门外。"""
    if actor.id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能停用当前登录的账号")
    if user.is_admin and _count_other_active_admins(db, user.id) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="至少要保留一个启用中的管理员")


def _count_other_active_admins(db: Session, exclude_user_id: int) -> int:
    stmt = (
        select(func.count(func.distinct(User.id)))
        .outerjoin(user_roles, user_roles.c.user_id == User.id)
        .outerjoin(Role, Role.id == user_roles.c.role_id)
        .where(
            User.is_active.is_(True),
            User.id != exclude_user_id,
            Role.role_key == "admin",
            Role.status == "0",
        )
    )
    return int(db.execute(stmt).scalar_one())


def _load_roles(db: Session, role_ids: list[int]) -> list[Role]:
    unique_ids = set(role_ids)
    if not unique_ids:
        return []
    roles = list(db.execute(select(Role).where(Role.id.in_(unique_ids), Role.status == "0")).scalars())
    if len(roles) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="包含不存在或已停用的角色")
    return roles


def _ensure_dept_exists(db: Session, dept_id: int | None) -> None:
    if dept_id is not None and db.get(Dept, dept_id) is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="部门不存在")


def authenticate(db: Session, username: str, password: str) -> User:
    user = get_by_username(db, username)
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已停用")
    user.login_date = utcnow()
    db.commit()
    db.refresh(user)
    return user
