"""成员相关业务。"""

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User, UserRole
from app.schemas.user import UserCreate, UserUpdate


def list_users(db: Session, include_inactive: bool = False) -> list[User]:
    stmt = select(User).order_by(User.id)
    if not include_inactive:
        stmt = stmt.where(User.is_active.is_(True))
    return list(db.execute(stmt).scalars())


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="成员不存在")
    return user


def get_by_username(db: Session, username: str) -> User | None:
    return db.execute(select(User).where(User.username == username)).scalar_one_or_none()


def create_user(db: Session, payload: UserCreate) -> User:
    if get_by_username(db, payload.username):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="用户名已存在")
    if payload.email and db.execute(select(User).where(User.email == payload.email)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="邮箱已被使用")

    user = User(
        username=payload.username,
        display_name=payload.display_name,
        email=payload.email,
        role=payload.role,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


# 这几列在库里是 NOT NULL，显式传 null 一律当"不改"，别到 DB 层才炸 500
NON_NULLABLE_FIELDS = ("display_name", "role", "is_active")


def update_user(db: Session, user: User, payload: UserUpdate, actor: User) -> User:
    data = payload.model_dump(exclude_unset=True)

    if data.get("is_active") is False:
        _ensure_can_deactivate(db, user, actor)

    if password := data.pop("password", None):
        user.hashed_password = hash_password(password)
    if email := data.pop("email", None):
        existing = db.execute(select(User).where(User.email == email, User.id != user.id)).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="邮箱已被使用")
        user.email = email

    for field_name, value in data.items():
        if value is None and field_name in NON_NULLABLE_FIELDS:
            continue
        setattr(user, field_name, value)

    db.commit()
    db.refresh(user)
    return user


def _ensure_can_deactivate(db: Session, user: User, actor: User) -> None:
    """停用账号的两条硬约束，防的是不小心把所有人锁在门外。

    停用之后没有任何自助找回入口，只能改数据库，所以在接口层就拦住：
    不能停用自己，也不能停掉最后一个还在用的管理员。
    """
    if actor.id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能停用当前登录的账号")

    if user.role != UserRole.ADMIN:
        return

    remaining = db.execute(
        select(func.count(User.id)).where(User.role == UserRole.ADMIN, User.is_active.is_(True), User.id != user.id)
    ).scalar_one()

    if not remaining:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="至少要保留一个启用中的管理员")


def authenticate(db: Session, username: str, password: str) -> User:
    user = get_by_username(db, username)
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已停用")
    return user
