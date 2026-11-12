"""资料库审计事件。"""

from sqlalchemy.orm import Session

from app.models import LibraryEvent


def add_event(
    db: Session,
    document_id: int,
    kind: str,
    message: str,
    *,
    actor_id: int | None = None,
    version_id: int | None = None,
    meta: dict | None = None,
) -> None:
    """追加资料处理事件。"""
    db.add(
        LibraryEvent(
            document_id=document_id,
            version_id=version_id,
            actor_id=actor_id,
            kind=kind,
            message=message,
            meta=meta,
        )
    )
