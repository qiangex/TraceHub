"""单位级访问与编辑状态守卫。"""

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.permissions import PERM_OPS_UNIT_DELETE_APPROVE, has_permission
from app.models import OpsUnit, User


def ensure_unit_editable(unit: OpsUnit) -> None:
    """待审批期间冻结单位和全部子资源编辑。"""
    if unit.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="单位已移入回收站")
    if unit.delete_requested_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="单位正在等待管理员确认删除，暂不能修改",
        )


def ensure_child_deletable(db: Session, unit: OpsUnit, actor: User) -> None:
    """锁定后普通用户不能删除子资源，管理员可以执行删除并留痕。"""
    ensure_unit_editable(unit)
    if unit.is_locked and not has_permission(db, actor, PERM_OPS_UNIT_DELETE_APPROVE):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单位已锁定，只有系统管理员可以删除关联数据",
        )
