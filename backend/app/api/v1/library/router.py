"""资料库接口聚合。"""

from fastapi import APIRouter

from app.api.v1.library import documents, import_tasks, links, uploads, versions

router = APIRouter()
router.include_router(import_tasks.router)
router.include_router(uploads.router)
router.include_router(documents.router)
router.include_router(versions.router)
router.include_router(links.router)
