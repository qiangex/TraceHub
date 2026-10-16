"""成员管理。"""

from fastapi import APIRouter, status

from app.core.deps import AdminUser, CurrentUser, DbSession, WriterUser
from app.schemas.user import UserBrief, UserCreate, UserOut, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/users", tags=["成员"])


@router.get("", response_model=list[UserOut], summary="成员列表")
def list_users(db: DbSession, _: CurrentUser, include_inactive: bool = False) -> list[UserOut]:
    return [UserOut.model_validate(user) for user in user_service.list_users(db, include_inactive)]


@router.get("/options", response_model=list[UserBrief], summary="成员下拉选项")
def user_options(db: DbSession, _: CurrentUser) -> list[UserBrief]:
    return [UserBrief.model_validate(user) for user in user_service.list_users(db)]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="新增成员")
def create_user(payload: UserCreate, db: DbSession, _: AdminUser) -> UserOut:
    return UserOut.model_validate(user_service.create_user(db, payload))


@router.patch("/{user_id}", response_model=UserOut, summary="更新成员")
def update_user(user_id: int, payload: UserUpdate, db: DbSession, actor: WriterUser) -> UserOut:
    target = user_service.get_user(db, user_id)
    # 非管理员只能修改自己，且不能改角色与启用状态
    if not actor.is_admin:
        if actor.id != target.id:
            from fastapi import HTTPException

            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="只能修改自己的信息")
        # 不是"设成 None"，是根本不带这两个字段：
        # 带上 None 会被 update_user 当成"改成空值"，role / is_active 是 NOT NULL，直接炸 500。
        payload = UserUpdate.model_validate(payload.model_dump(exclude={"role", "is_active"}, exclude_unset=True))
    return UserOut.model_validate(user_service.update_user(db, target, payload, actor))
