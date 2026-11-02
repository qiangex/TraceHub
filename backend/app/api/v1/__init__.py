"""v1 路由聚合。"""

from fastapi import APIRouter

from app.api.v1 import (
    ai,
    attachments,
    auth,
    calendar,
    code,
    depts,
    documents,
    integrations,
    items,
    library,
    menus,
    projects,
    reminders,
    roles,
    search,
    stats,
    tags,
    users,
    worklogs,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(depts.router)
api_router.include_router(roles.router)
api_router.include_router(menus.router)
api_router.include_router(projects.router)
api_router.include_router(tags.router)
api_router.include_router(items.router)
api_router.include_router(search.router)
api_router.include_router(stats.router)
api_router.include_router(reminders.router)
api_router.include_router(attachments.router)
api_router.include_router(ai.router)
api_router.include_router(calendar.router)
api_router.include_router(code.router)
api_router.include_router(integrations.router)
api_router.include_router(worklogs.router)
api_router.include_router(documents.router)
api_router.include_router(library.router)
