"""台账域接口聚合。"""

from fastapi import APIRouter

from app.api.v1.ledger import attachments, items, projects, reminders, tags, worklogs

router = APIRouter()
router.include_router(projects.router)
router.include_router(tags.router)
router.include_router(items.router)
router.include_router(reminders.router)
router.include_router(attachments.router)
router.include_router(worklogs.router)
