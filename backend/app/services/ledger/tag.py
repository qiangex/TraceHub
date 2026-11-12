"""标签相关业务。"""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Tag
from app.schemas.ledger.tag import TagCreate, TagUpdate


def list_tags(db: Session) -> list[Tag]:
    """列出全部标签。"""
    return list(db.execute(select(Tag).order_by(Tag.name)).scalars())


def get_tag(db: Session, tag_id: int) -> Tag:
    """按 ID 读取标签。"""
    tag = db.get(Tag, tag_id)
    if tag is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="标签不存在")
    return tag


def get_or_create_by_name(db: Session, name: str) -> Tag:
    """AI 解析出标签名时使用，避免重复创建。"""
    name = name.strip()
    tag = db.execute(select(Tag).where(Tag.name == name)).scalar_one_or_none()
    if tag:
        return tag
    tag = Tag(name=name)
    db.add(tag)
    db.flush()
    return tag


def create_tag(db: Session, payload: TagCreate) -> Tag:
    """创建标签。"""
    if db.execute(select(Tag).where(Tag.name == payload.name)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="标签已存在")
    tag = Tag(**payload.model_dump())
    db.add(tag)
    db.commit()
    db.refresh(tag)
    return tag


def update_tag(db: Session, tag: Tag, payload: TagUpdate) -> Tag:
    """更新标签。"""
    data = payload.model_dump(exclude_unset=True)
    if name := data.get("name"):
        existing = db.execute(select(Tag).where(Tag.name == name, Tag.id != tag.id)).scalar_one_or_none()
        if existing:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="标签已存在")
    for field_name, value in data.items():
        setattr(tag, field_name, value)
    db.commit()
    db.refresh(tag)
    return tag


def delete_tag(db: Session, tag: Tag) -> None:
    """删除标签。"""
    db.delete(tag)
    db.commit()
