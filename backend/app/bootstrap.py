"""在初始化账号缺失时创建首个可登录账号。

标准初始化由 `0003_current_schema.py` 写入当前账号、部门、角色和授权；
本命令是可重复执行的兜底，只在指定账号不存在时创建一个拥有全部菜单的管理角色。
创建完成后，账号、角色、角色菜单关系全部与其他数据一样，可在系统管理中动态调整。
"""

import argparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.permissions import PROTECTED_ADMIN_ROLE_KEY
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Dept, Menu, Role, User


def bootstrap(
    db: Session,
    *,
    username: str,
    password: str,
    display_name: str,
    role_name: str,
) -> tuple[User, bool]:
    """幂等创建首个账号；已存在同名账号时不修改其角色或权限。"""
    username = username.strip()
    display_name = display_name.strip() or username
    role_name = role_name.strip()
    if not username:
        raise ValueError("初始化账号不能为空")
    if len(password) < 6:
        raise ValueError("初始化密码不能少于 6 位")
    if not role_name:
        raise ValueError("初始化角色名称不能为空")

    existing = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if existing is not None:
        return existing, False

    menus = list(db.execute(select(Menu).order_by(Menu.id)).scalars())
    if not menus:
        raise RuntimeError("系统菜单尚未初始化，请先执行 alembic upgrade head")

    root_dept = db.execute(select(Dept).order_by(Dept.id)).scalars().first()
    role = Role(
        role_name=role_name,
        role_key=PROTECTED_ADMIN_ROLE_KEY,
        role_sort=1,
        data_scope="1",
        status="0",
        remark="首次初始化创建，可在角色管理中动态调整",
    )
    role.menus = menus
    user = User(
        username=username,
        display_name=display_name,
        hashed_password=hash_password(password),
        dept_id=root_dept.id if root_dept else None,
        roles=[role],
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, True


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="创建 TraceHub 首个账号和初始角色")
    parser.add_argument("--username", default=settings.bootstrap_admin_username)
    parser.add_argument("--password", default=settings.bootstrap_admin_password)
    parser.add_argument("--display-name", default=settings.bootstrap_admin_display_name)
    parser.add_argument("--role-name", default=settings.bootstrap_admin_role_name)
    args = parser.parse_args()

    if not args.username or not args.password:
        parser.error(
            "缺少初始化账号或密码；请设置 BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD，"
            "或传 --username / --password"
        )

    try:
        with SessionLocal() as db:
            user, created = bootstrap(
                db,
                username=args.username,
                password=args.password,
                display_name=args.display_name,
                role_name=args.role_name,
            )
    except (RuntimeError, ValueError) as exc:
        parser.error(str(exc))

    if created:
        print(f"已创建初始账号：{user.username}")
    else:
        print(f"初始账号已存在，未修改：{user.username}")


if __name__ == "__main__":
    main()
