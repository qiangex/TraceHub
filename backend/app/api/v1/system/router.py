"""系统域接口聚合。"""

from fastapi import APIRouter

from app.api.v1.system import auth, depts, menus, roles, users

router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(depts.router)
router.include_router(roles.router)
router.include_router(menus.router)
