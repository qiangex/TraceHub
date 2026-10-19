"""菜单权限树业务。"""

from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Menu, MenuType
from app.schemas.menu import MenuCreate, MenuNode, MenuUpdate

# 静态路由是页面的唯一来源；菜单表只维护已存在路由的显示与权限信息。
STATIC_ROUTES: dict[str, dict[str, str]] = {
    "inbox": {"path": "/inbox", "component": "views/inbox/index.vue"},
    "records": {"path": "/records", "component": ""},
    "records_projects": {"path": "/records/projects", "component": "views/records/projects/index.vue"},
    "records_ledger": {"path": "/records/ledger", "component": "views/records/ledger/index.vue"},
    "records_search": {"path": "/records/search", "component": "views/records/search/index.vue"},
    "records_board": {"path": "/records/board", "component": "views/records/board/index.vue"},
    "summary": {"path": "/summary", "component": ""},
    "summary_reports": {"path": "/summary/reports", "component": "views/summary/reports/index.vue"},
    "summary_worklogs": {"path": "/summary/worklogs", "component": "views/summary/worklogs/index.vue"},
    "settings": {"path": "/settings", "component": ""},
    "settings_tag": {"path": "/settings/tag", "component": "views/settings/tag/index.vue"},
    "settings_user": {"path": "/settings/user", "component": "views/settings/user/index.vue"},
    "settings_role": {"path": "/settings/role", "component": "views/settings/role/index.vue"},
    "settings_menu": {"path": "/settings/menu", "component": "views/settings/menu/index.vue"},
    "settings_dept": {"path": "/settings/dept", "component": "views/settings/dept/index.vue"},
    "settings_ai": {"path": "/settings/ai", "component": "views/settings/ai/index.vue"},
}


def list_menus(
    db: Session,
    keyword: str | None = None,
    menu_status: str | None = None,
    menu_type: str | None = None,
) -> list[Menu]:
    stmt = select(Menu).order_by(Menu.order_num, Menu.id)
    if menu_status in {"0", "1"}:
        stmt = stmt.where(Menu.status == menu_status)
    if menu_type in {"M", "C", "F"}:
        stmt = stmt.where(Menu.menu_type == menu_type)
    if keyword:
        value = f"%{keyword.strip()}%"
        stmt = stmt.where(Menu.menu_name.ilike(value) | Menu.perms.ilike(value) | Menu.route_name.ilike(value))
    return list(db.execute(stmt).scalars())


def get_menu(db: Session, menu_id: int) -> Menu:
    menu = db.get(Menu, menu_id)
    if menu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜单不存在")
    return menu


def build_tree(
    db: Session,
    keyword: str | None = None,
    menu_status: str | None = None,
    menu_type: str | None = None,
) -> list[MenuNode]:
    all_menus = list(db.execute(select(Menu).order_by(Menu.order_num, Menu.id)).scalars())
    by_id = {menu.id: menu for menu in all_menus}
    matched_ids: set[int] | None = None
    if keyword or menu_status in {"0", "1"} or menu_type in {"M", "C", "F"}:
        query = (keyword or "").strip().lower()
        matched_ids = {
            menu.id
            for menu in all_menus
            if (
                not query
                or query in menu.menu_name.lower()
                or query in (menu.perms or "").lower()
                or query in (menu.route_name or "").lower()
            )
            and (menu_status not in {"0", "1"} or menu.status == menu_status)
            and (menu_type not in {"M", "C", "F"} or menu.menu_type == menu_type)
        }
        for menu_id in list(matched_ids):
            current = by_id.get(menu_id)
            while current and current.parent_id and current.parent_id in by_id:
                matched_ids.add(current.parent_id)
                current = by_id[current.parent_id]

    children: dict[int | None, list[Menu]] = defaultdict(list)
    for menu in all_menus:
        if matched_ids is None or menu.id in matched_ids:
            children[menu.parent_id].append(menu)

    def make_node(menu: Menu) -> MenuNode:
        node = MenuNode.model_validate(menu)
        node.children = [make_node(child) for child in children.get(menu.id, [])]
        return node

    roots = children.get(None, [])
    if matched_ids is not None:
        roots = [menu for menu in roots if menu.id in matched_ids]
    return [make_node(menu) for menu in roots]


def create_menu(db: Session, payload: MenuCreate) -> Menu:
    _validate_parent(db, payload.parent_id)
    data = payload.model_dump()
    data["is_builtin"] = False
    _validate_menu_payload(db, data)
    if data["menu_type"] == MenuType.MENU:
        route = STATIC_ROUTES[data["route_name"]]
        data["path"] = data.get("path") or route["path"]
        data["component"] = data.get("component") or route["component"]
    menu = Menu(**data)
    db.add(menu)
    db.commit()
    db.refresh(menu)
    return menu


def update_menu(db: Session, menu: Menu, payload: MenuUpdate) -> Menu:
    data = payload.model_dump(exclude_unset=True)
    merged = {
        "menu_type": data.get("menu_type", menu.menu_type),
        "route_name": data.get("route_name", menu.route_name),
        "perms": data.get("perms", menu.perms),
        "path": data.get("path", menu.path),
        "component": data.get("component", menu.component),
    }
    if "parent_id" in data:
        _validate_parent(db, data["parent_id"], exclude_id=menu.id)
    if menu.is_builtin and (
        merged["menu_type"] != menu.menu_type or merged["route_name"] != menu.route_name
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置菜单不能修改类型或路由名")
    _validate_menu_payload(db, merged, exclude_id=menu.id)

    for field_name, value in data.items():
        setattr(menu, field_name, value)
    if merged["menu_type"] == MenuType.MENU and merged["route_name"] in STATIC_ROUTES:
        route = STATIC_ROUTES[merged["route_name"]]
        menu.path = menu.path or route["path"]
        menu.component = menu.component or route["component"]

    db.commit()
    db.refresh(menu)
    return menu


def delete_menu(db: Session, menu: Menu) -> None:
    if menu.is_builtin:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="内置菜单不能删除")
    if db.execute(select(Menu.id).where(Menu.parent_id == menu.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先删除该菜单下的子菜单")
    db.delete(menu)
    db.commit()


def _validate_parent(db: Session, parent_id: int | None, exclude_id: int | None = None) -> None:
    if parent_id is None:
        return
    parent = get_menu(db, parent_id)
    if parent.menu_type == MenuType.BUTTON:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="按钮菜单不能作为上级菜单")
    if exclude_id is not None:
        current: Menu | None = parent
        while current:
            if current.id == exclude_id:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上级菜单不能是当前菜单或其子菜单")
            current = db.get(Menu, current.parent_id) if current.parent_id else None


def _validate_menu_payload(db: Session, data: dict, exclude_id: int | None = None) -> None:
    menu_type = data.get("menu_type")
    route_name = data.get("route_name")
    perms = data.get("perms")

    if menu_type == MenuType.MENU:
        if not route_name or route_name not in STATIC_ROUTES:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="页面菜单必须关联已注册的静态路由")
    if menu_type == MenuType.BUTTON and not perms:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="按钮菜单必须填写权限标识")

    if route_name:
        stmt = select(Menu.id).where(Menu.route_name == route_name)
        if exclude_id is not None:
            stmt = stmt.where(Menu.id != exclude_id)
        if db.execute(stmt.limit(1)).scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="路由名已被其他菜单使用")
