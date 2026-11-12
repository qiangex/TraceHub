"""AI 接口聚合。"""

from fastapi import APIRouter

from app.api.v1.ai import call_logs, capabilities, providers, settings

router = APIRouter()
router.include_router(settings.router)
router.include_router(providers.router)
router.include_router(call_logs.router)
router.include_router(capabilities.router)
