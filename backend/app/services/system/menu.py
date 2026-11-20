"""菜单权限树业务。"""

import json
from collections import defaultdict

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.permissions import ensure_menu_change_authorized
from app.models import Menu, MenuType, User
from app.schemas.system.menu import MenuCreate, MenuNode, MenuUpdate

# 静态路由是页面的唯一来源；菜单表只维护已存在路由的显示与权限信息。
STATIC_ROUTES: dict[str, dict[str, str]] = {
    "inbox": {"path": "/inbox", "component": "views/inbox/index.vue"},
    "ledger": {"path": "/ledger", "component": ""},
    "ledger_projects": {"path": "/ledger/projects", "component": "views/ledger/projects/index.vue"},
    "ledger_items": {"path": "/ledger/items", "component": "views/ledger/items/index.vue"},
    "ledger_board": {"path": "/ledger/board", "component": "views/ledger/board/index.vue"},
    "search": {"path": "/search", "component": "views/search/index.vue"},
    "library": {"path": "/library", "component": ""},
    "library_documents": {"path": "/library/documents", "component": "views/library/documents/index.vue"},
    "library_imports": {"path": "/library/imports", "component": "views/library/imports/index.vue"},
    "ops": {"path": "/ops", "component": ""},
    "ops_units": {"path": "/ops/units", "component": "views/ops/units/index.vue"},
    "summary": {"path": "/summary", "component": ""},
    "summary_reports": {"path": "/summary/reports", "component": "views/summary/reports/index.vue"},
    "summary_worklogs": {"path": "/summary/worklogs", "component": "views/summary/worklogs/index.vue"},
    "sys": {"path": "/system", "component": ""},
    "sys_tag": {"path": "/system/tag", "component": "views/system/tag/index.vue"},
    "sys_user": {"path": "/system/user", "component": "views/system/user/index.vue"},
    "sys_role": {"path": "/system/role", "component": "views/system/role/index.vue"},
    "sys_menu": {"path": "/system/menu", "component": "views/system/menu/index.vue"},
    "sys_dept": {"path": "/system/dept", "component": "views/system/dept/index.vue"},
    "sys_ai": {"path": "/system/ai", "component": ""},
    "sys_ai_models": {
        "path": "/system/ai/models",
        "component": "views/system/ai/models/index.vue",
    },
    "sys_ai_logs": {
        "path": "/system/ai/logs",
        "component": "views/system/ai/logs/index.vue",
    },
}


def get_menu(db: Session, menu_id: int) -> Menu:
    """按 ID 读取菜单。"""
    menu = db.get(Menu, menu_id)
    if menu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="菜单不存在")
    return menu


def build_menu_tree(
    db: Session,
    keyword: str | None = None,
    menu_status: str | None = None,
) -> list[MenuNode]:
    """构建菜单树。"""
    all_menus = list(db.execute(select(Menu).order_by(Menu.order_num, Menu.id)).scalars())
    return build_menu_tree_from_menus(all_menus, keyword, menu_status)


def build_menu_tree_from_menus(
    all_menus: list[Menu],
    keyword: str | None = None,
    menu_status: str | None = None,
) -> list[MenuNode]:
    """用已加载的菜单构建树，供需要先按权限裁剪的场景复用。"""
    all_menus = sorted(all_menus, key=lambda menu: (menu.order_num, menu.id))
    by_id = {menu.id: menu for menu in all_menus}
    matched_ids: set[int] | None = None
    if keyword or menu_status in {"0", "1"}:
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
        """递归构建菜单树节点。"""
        node = MenuNode.model_validate(menu)
        node.children = [make_node(child) for child in children.get(menu.id, [])]
        return node

    roots = children.get(None, [])
    if matched_ids is not None:
        roots = [menu for menu in roots if menu.id in matched_ids]
    return [make_node(menu) for menu in roots]


def create_menu(db: Session, payload: MenuCreate, actor: User) -> Menu:
    """创建菜单。"""
    _validate_parent(db, payload.parent_id)
    data = payload.model_dump()
    _validate_menu_payload(db, data)
    ensure_menu_change_authorized(
        db,
        actor,
        perms=data["perms"],
        route_name=data["route_name"],
        parent_id=data["parent_id"],
    )
    if data["menu_type"] == MenuType.MENU:
        route = STATIC_ROUTES[data["route_name"]]
        # 静态路由是页面路径与组件的唯一来源，避免旧值或伪造值覆盖真实入口。
        data["path"] = route["path"]
        data["component"] = route["component"]
    menu = Menu(**data)
    db.add(menu)
    db.commit()
    db.refresh(menu)
    return menu


def update_menu(db: Session, menu: Menu, payload: MenuUpdate, actor: User) -> Menu:
    """更新菜单。"""
    data = payload.model_dump(exclude_unset=True)
    if (
        data.get("menu_type") == MenuType.BUTTON
        and db.execute(select(Menu.id).where(Menu.parent_id == menu.id).limit(1)).scalar_one_or_none()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="存在子菜单时不能改为按钮菜单",
        )
    merged = {
        "menu_type": data.get("menu_type", menu.menu_type),
        "route_name": data.get("route_name", menu.route_name),
        "perms": data.get("perms", menu.perms),
        "path": data.get("path", menu.path),
        "component": data.get("component", menu.component),
        "query_param": data.get("query_param", menu.query_param),
        "active_menu": data.get("active_menu", menu.active_menu),
    }
    if "parent_id" in data:
        _validate_parent(db, data["parent_id"], exclude_id=menu.id)
    _validate_menu_payload(db, merged, exclude_id=menu.id)
    ensure_menu_change_authorized(
        db,
        actor,
        perms=merged["perms"],
        route_name=merged["route_name"],
        parent_id=data.get("parent_id", menu.parent_id),
    )

    for field_name, value in data.items():
        setattr(menu, field_name, value)
    if merged["menu_type"] == MenuType.MENU and merged["route_name"] in STATIC_ROUTES:
        route = STATIC_ROUTES[merged["route_name"]]
        menu.path = route["path"]
        menu.component = route["component"]

    db.commit()
    db.refresh(menu)
    return menu


def delete_menu(db: Session, menu: Menu) -> None:
    """删除菜单。"""
    if db.execute(select(Menu.id).where(Menu.parent_id == menu.id).limit(1)).scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请先删除该菜单下的子菜单")
    db.delete(menu)
    db.commit()


def cascade_delete_menus(db: Session, menu_ids: list[int]) -> None:
    """删除选中菜单及其所有子孙菜单。"""
    unique_ids = set(menu_ids)
    menus = list(db.execute(select(Menu).where(Menu.id.in_(unique_ids))).scalars())
    if len(menus) != len(unique_ids):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="部分菜单不存在")

    all_menus = list(db.execute(select(Menu)).scalars())
    children: dict[int | None, list[Menu]] = defaultdict(list)
    for menu in all_menus:
        children[menu.parent_id].append(menu)

    deleting = {menu.id for menu in menus}
    stack = list(deleting)
    while stack:
        parent_id = stack.pop()
        for child in children.get(parent_id, []):
            if child.id not in deleting:
                deleting.add(child.id)
                stack.append(child.id)

    db.execute(delete(Menu).where(Menu.id.in_(deleting)))
    db.commit()


def _validate_parent(db: Session, parent_id: int | None, exclude_id: int | None = None) -> None:
    """校验父菜单存在且不是按钮。"""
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
    """校验菜单类型、路由和权限字段组合。"""
    menu_type = data.get("menu_type")
    route_name = data.get("route_name")
    perms = data.get("perms")
    query_param = data.get("query_param")
    active_menu = data.get("active_menu")

    if menu_type == MenuType.MENU:
        route = STATIC_ROUTES.get(route_name or "")
        if not route or not route["component"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="页面菜单必须关联已注册页面")
    elif route_name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="只有页面菜单可以关联路由名")
    if menu_type == MenuType.BUTTON and not perms:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="按钮菜单必须填写权限标识")

    if route_name:
        stmt = select(Menu.id).where(Menu.route_name == route_name)
        if exclude_id is not None:
            stmt = stmt.where(Menu.id != exclude_id)
        if db.execute(stmt.limit(1)).scalar_one_or_none():
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="路由名已被其他菜单使用")
    if query_param:
        try:
            query = json.loads(query_param)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="路由参数不是有效的 JSON") from exc
        if not isinstance(query, dict):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="路由参数必须是 JSON 对象")
    if active_menu and (active_menu not in STATIC_ROUTES or not STATIC_ROUTES[active_menu]["component"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="激活路由必须是已注册页面")
