"""初始化演示数据。

设计成幂等：重复执行不会产生重复数据。账号和角色来自基线迁移，
初始化账号缺失时可由 app.bootstrap 兜底创建；本模块不写入固定用户或角色。
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import local_today
from app.db.base import utcnow
from app.db.session import SessionLocal
from app.models import Dept, Item, Project, Tag, User
from app.models.enums import CLOSED_STATUSES, ItemStatus, ItemType, Priority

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
        "assign_to_actor": True,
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
        "assign_to_actor": True,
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
        "assign_to_actor": True,
        "due_offset": 5,
        "source": "技术方案讨论",
    },
]


def seed(db: Session) -> None:
    actor = db.execute(select(User).order_by(User.id)).scalars().first()
    dept_id = actor.dept_id if actor and actor.dept_id else None
    if dept_id is None:
        dept_id = db.execute(
            select(Dept.id).where(Dept.status == "0").order_by(Dept.id).limit(1)
        ).scalar_one_or_none()
    if dept_id is None:
        raise RuntimeError("系统还没有可用部门，请先执行 app.bootstrap")

    projects: dict[str, Project] = {}
    for name in DEMO_PROJECTS:
        project = db.execute(select(Project).where(Project.name == name)).scalar_one_or_none()
        if project is None:
            project = Project(
                name=name,
                owner_id=actor.id if actor else None,
                dept_id=dept_id,
            )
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
            assign_to_actor = spec.pop("assign_to_actor", False)
            item = Item(
                **spec,
                project_id=projects[project_name].id,
                dept_id=projects[project_name].dept_id,
                reporter_id=actor.id if actor else None,
                assignee_id=actor.id if assign_to_actor and actor else None,
                due_date=today + timedelta(days=offset),
            )
            # 直接构造的实例在 flush 之前拿不到列默认值，completed_at 必须显式给
            if item.status in CLOSED_STATUSES:
                item.completed_at = utcnow()
            db.add(item)
        print(f"已创建 {len(DEMO_ITEMS)} 条演示记录")

    db.commit()


def main() -> None:
    with SessionLocal() as db:
        seed(db)
    print("初始化完成。")


if __name__ == "__main__":
    main()
