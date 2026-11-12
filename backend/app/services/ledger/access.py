"""记录读取权限的业务封装。"""

from sqlalchemy.orm import Session

from app.core.data_scope import resolve_data_scope
from app.core.menu_access import ITEM_READ_MENUS
from app.core.permissions import has_any_menu_access
from app.models import Item, User
from app.services.ledger import item as item_service
from app.services.library import link as link_service


def get_readable_item(db: Session, user: User, item_id: int) -> Item:
    """按菜单权限读取记录；资料库读者只能读取已关联的记录。"""
    data_scope = resolve_data_scope(db, user)
    if has_any_menu_access(db, user, ITEM_READ_MENUS):
        return item_service.get_item(db, item_id, data_scope=data_scope)
    return link_service.get_linked_item(db, item_id, data_scope)
