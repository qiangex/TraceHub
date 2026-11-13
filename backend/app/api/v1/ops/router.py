"""运维档案接口聚合。"""

from fastapi import APIRouter

from app.api.v1.ops import (
    attachments,
    databases,
    delete_requests,
    deployments,
    purge_records,
    servers,
    units,
)

router = APIRouter()
router.include_router(units.router)
router.include_router(servers.router)
router.include_router(deployments.router)
router.include_router(databases.router)
router.include_router(attachments.router)
router.include_router(delete_requests.router)
router.include_router(purge_records.router)
