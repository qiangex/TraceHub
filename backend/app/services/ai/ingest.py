"""把自然语言消息归一化为记录。

这是录入入口归一化的唯一实现：网页、导入任务和 AI 解析都走这里。
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.data_scope import DataScope, apply_project_scope, apply_user_scope, can_access_user
from app.models import Item, Project, Tag, User
from app.schemas.ai.ingest import AiParseResultOut, AiSimilarHit
from app.schemas.ledger.item import ItemBrief, ItemCreate
from app.services.ai.parser import ParseResult, build_item_draft
from app.services.ai.reports import build_weekly_report, summarize_item
from app.services.ledger import item as item_service
from app.services.ledger import tag as tag_service
from app.services.ledger.similarity import similar_items

__all__ = [
    "build_context",
    "ingest_text",
    "parse_item_draft",
    "summarize_item",
    "build_weekly_report",
]


def build_context(
    db: Session,
    project_id: int | None = None,
    data_scope: DataScope | None = None,
) -> dict:
    """把库里已有的项目 / 成员 / 标签名喂给解析器，提高命中率。"""
    projects = list(db.execute(apply_project_scope(select(Project), data_scope)).scalars())
    users = list(db.execute(select(User).where(User.is_active.is_(True))).scalars())
    users = [user for user in users if can_access_user(user, data_scope)]
    tags = list(db.execute(select(Tag)).scalars())

    if project_id is not None:
        projects = [project for project in projects if project.id == project_id]

    return {
        "projects": [project.name for project in projects],
        "users": [user.display_name for user in users] + [user.username for user in users],
        "tags": [tag.name for tag in tags],
    }


def _resolve_project(
    db: Session,
    name: str | None,
    fallback_id: int | None,
    data_scope: DataScope | None,
) -> Project | None:
    """按名称匹配项目并校验数据范围。"""
    if name:
        project = db.execute(
            apply_project_scope(select(Project).where(Project.name == name), data_scope)
        ).scalar_one_or_none()
        if project:
            return project
    if not fallback_id:
        return None
    return db.execute(
        apply_project_scope(select(Project).where(Project.id == fallback_id), data_scope)
    ).scalar_one_or_none()


def _resolve_user(db: Session, name: str | None, data_scope: DataScope | None) -> User | None:
    """按姓名匹配在职用户并校验数据范围。"""
    if not name:
        return None
    stmt = apply_user_scope(select(User).where(User.is_active.is_(True)), data_scope)
    exact = db.execute(stmt.where(User.username == name)).scalar_one_or_none()
    if exact is not None:
        return exact
    candidates = list(db.execute(stmt.where(User.display_name == name).limit(2)).scalars())
    return candidates[0] if len(candidates) == 1 else None


def parse_item_draft(
    db: Session,
    text: str,
    *,
    project_id: int | None = None,
    use_llm: bool = True,
    with_similar: bool = True,
    data_scope: DataScope | None = None,
    user_id: int | None = None,
) -> AiParseResultOut:
    """解析文本为草稿，并把名称解析成 ID，附带可能的重复项。"""
    context = build_context(db, project_id, data_scope)
    result: ParseResult = build_item_draft(
        text,
        context,
        use_llm=use_llm,
        db=db,
        user_id=user_id,
        scene="ai.parse",
    )

    project = _resolve_project(db, result.project_name, project_id, data_scope)
    assignee = _resolve_user(db, result.assignee_name, data_scope)

    # 模型/规则给出的名称对不上库里的记录时，保留可读名称并给出提示，
    # 避免用户以为负责人生成好了却发现 ID 是空的
    warnings: list[str] = []
    if result.project_name and project is None:
        warnings.append(f"项目「{result.project_name}」在系统里没找到，请确认名称或从列表选择。")
    if result.assignee_name and assignee is None:
        warnings.append(f"负责人「{result.assignee_name}」未匹配到唯一在职成员，请从列表选择。")

    tags: list[Tag] = []
    for name in result.tag_names:
        tag = db.execute(select(Tag).where(Tag.name == name)).scalar_one_or_none()
        if tag:
            tags.append(tag)

    similar: list[AiSimilarHit] = []
    if with_similar:
        hits = similar_items(
            db,
            result.title,
            project_id=project.id if project else project_id,
            limit=3,
            threshold=0.5,
            data_scope=data_scope,
        )
        similar = [
            AiSimilarHit(item=ItemBrief.model_validate(hit["item"]), score=hit["score"])
            for hit in hits
        ]

    return AiParseResultOut(
        type=result.type,
        title=result.title,
        description=result.description,
        due_date=result.due_date,
        priority=result.priority,
        project_id=project.id if project else None,
        project_name=project.name if project else result.project_name,
        assignee_id=assignee.id if assignee else None,
        assignee_name=assignee.display_name if assignee else result.assignee_name,
        tag_ids=[tag.id for tag in tags],
        tag_names=[tag.name for tag in tags] or result.tag_names,
        matched=result.matched,
        confidence=result.confidence,
        source=result.source,
        similar=similar,
        warnings=warnings,
    )


def ingest_text(
    db: Session,
    text: str,
    actor: User,
    *,
    project_id: int | None = None,
    use_llm: bool = True,
    source: str | None = None,
    auto_create: bool = True,
    data_scope: DataScope | None = None,
) -> tuple[AiParseResultOut, Item | None]:
    """解析文本并（可选）直接落库。返回草稿与创建出的记录。"""
    draft = parse_item_draft(
        db,
        text,
        project_id=project_id,
        use_llm=use_llm,
        data_scope=data_scope,
        user_id=actor.id,
    )
    if not auto_create:
        return draft, None

    # 解析出的新标签按需创建，避免用户还要先手工建标签
    existing_names = {tag.name for tag in tag_service.list_tags(db)}
    tag_ids = list(draft.tag_ids)
    for name in draft.tag_names:
        if name in existing_names:
            continue
        tag_ids.append(tag_service.get_or_create_by_name(db, name).id)
        existing_names.add(name)
    db.commit()

    payload = ItemCreate(
        title=draft.title,
        type=draft.type,
        # 记录内容使用整理后的描述，完整输入另存到 raw_text 供追溯。
        description=draft.description,
        project_id=draft.project_id,
        assignee_id=draft.assignee_id,
        priority=draft.priority,
        due_date=draft.due_date,
        source=source or "ai",
        raw_text=text,
        tag_ids=tag_ids,
        ai_meta={
            "confidence": draft.confidence,
            "source": draft.source,
            "matched": draft.matched,
        },
    )
    item = item_service.create_item(db, payload, actor, data_scope=data_scope)
    return draft, item
