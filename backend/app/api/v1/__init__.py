"""v1 路由聚合。"""

from fastapi import APIRouter

from app.api.v1.ai import router as ai
from app.api.v1.ledger import router as ledger
from app.api.v1.library import router as library
from app.api.v1.ops import router as ops
from app.api.v1.system import router as system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(ledger.router)
api_router.include_router(library.router)
api_router.include_router(ops.router)
api_router.include_router(ai.router)
