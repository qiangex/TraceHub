"""初始化演示数据。

设计成幂等：重复执行不会产生重复数据。
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time import local_today
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import Dept, Item, Project, Role, Tag, User, UserRole
from app.models.enums import CLOSED_STATUSES, ItemStatus, ItemType, Priority

DEFAULT_ADMIN = {"username": "admin", "password": "admin123", "display_name": "管理员"}

DEMO_PROJECTS = ["官网改版", "客户 A 交付", "内部工具"]
DEMO_TAGS = [
    ("性能", "#F56C6C"),
    ("界面", "#409EFF"),
    ("权限", "#E6A23C"),
    ("数据", "#67C23A"),
]

DEMO_ITEMS = [
    {
        "type": ItemType.ISSUE,
        "title": "登录页在 Safari 上偶现白屏",
        "description": "客户反馈 iOS 17 Safari 打开登录页有概率白屏，需要抓一下控制台日志。",
        "status": ItemStatus.IN_PROGRESS,
        "priority": Priority.HIGH,
        "project": "官网改版",
        "assignee": "管理员",
        "due_offset": 3,
        "source": "客户群 · 2026-10-13",
    },
    {
        "type": ItemType.REQUIREMENT,
        "title": "导出报表支持按项目筛选",
        "description": "客户希望导出的 Excel 能按项目拆分 sheet。",
        "status": ItemStatus.PENDING,
        "priority": Priority.MEDIUM,
        "project": "客户 A 交付",
        "assignee": "管理员",
        "due_offset": 10,
        "source": "需求评审会",
    },
    {
        "type": ItemType.FOLLOWUP,
        "title": "确认第三方短信通道的并发上限",
        "status": ItemStatus.PENDING,
        "priority": Priority.LOW,
        "project": "客户 A 交付",
        "due_offset": -2,
        "source": "周会口头提出",
    },
    {
        "type": ItemType.FOLLOWUP,
        "title": "日志统一走 stdout，由容器收集",
        "description": "不再往本地文件写日志，避免容器里磁盘打满。",
        "status": ItemStatus.PENDING,
        "priority": Priority.MEDIUM,
        "project": "内部工具",
        "assignee": "管理员",
        "due_offset": 5,
        "source": "技术方案讨论",
    },
]


def seed(db: Session) -> None:
    admin = db.execute(select(User).where(User.username == DEFAULT_ADMIN["username"])).scalar_one_or_none()
    if admin is None:
        admin = User(
            username=DEFAULT_ADMIN["username"],
            display_name=DEFAULT_ADMIN["display_name"],
            email="admin@tracehub.local",
            hashed_password=hash_password(DEFAULT_ADMIN["password"]),
        )
        db.add(admin)
        db.flush()
        print(f"已创建管理员：{admin.username} / {DEFAULT_ADMIN['password']}")

    _seed_rbac(db, admin)

    projects: dict[str, Project] = {}
    for name in DEMO_PROJECTS:
        project = db.execute(select(Project).where(Project.name == name)).scalar_one_or_none()
        if project is None:
            project = Project(name=name, owner_id=admin.id)
            db.add(project)
            db.flush()
        projects[name] = project

    for name, color in DEMO_TAGS:
        if db.execute(select(Tag).where(Tag.name == name)).scalar_one_or_none() is None:
            db.add(Tag(name=name, color=color))
    db.flush()

    if db.execute(select(Item).limit(1)).scalar_one_or_none() is None:
        today = local_today()
        for template in DEMO_ITEMS:
            spec = dict(template)  # 复制一份，避免污染模块级常量
            offset = spec.pop("due_offset")
            project_name = spec.pop("project")
            assignee_name = spec.pop("assignee", None)
            item = Item(
                **spec,
                project_id=projects[project_name].id,
                reporter_id=admin.id,
                assignee_id=admin.id if assignee_name else None,
                due_date=today + timedelta(days=offset),
            )
            # 直接构造的实例在 flush 之前拿不到列默认值，completed_at 必须显式给
            if item.status in CLOSED_STATUSES:
                item.completed_at = utcnow()
            db.add(item)
        print(f"已创建 {len(DEMO_ITEMS)} 条演示记录")

    db.commit()


def _seed_rbac(db: Session, admin: User) -> None:
    """确保根部门、内置管理员角色和默认管理员的角色关联存在。"""
    root = db.execute(select(Dept).order_by(Dept.id)).scalars().first()
    if root is None:
        root = Dept(ancestors="0", dept_name="TraceHub", order_num=0, status="0", remark="系统根部门")
        db.add(root)
        db.flush()
    if admin.dept_id is None:
        admin.dept_id = root.id

    admin_role = db.execute(select(Role).where(Role.role_key == str(UserRole.ADMIN))).scalar_one_or_none()
    if admin_role is None:
        admin_role = Role(
            role_name="超级管理员",
            role_key=str(UserRole.ADMIN),
            role_sort=1,
            data_scope="1",
            status="0",
            is_builtin=True,
            remark="拥有全部管理权限",
        )
        db.add(admin_role)
        db.flush()
    if admin_role not in admin.roles:
        admin.roles.append(admin_role)


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("初始化完成。")


if __name__ == "__main__":
    main()
