"""首次账号初始化：只创建数据，不产生固定身份或权限旁路。"""

from sqlalchemy import select

from app.bootstrap import bootstrap
from app.models import Menu, Role, User


def test_bootstrap_creates_dynamic_user_role_and_menu_relations(db_session, client):
    page = Menu(
        menu_name="部门管理",
        route_name="sys_dept",
        menu_type="C",
        status="0",
        perms="system:dept:list",
    )
    button = Menu(
        menu_name="部门新增",
        menu_type="F",
        status="0",
        perms="system:dept:add",
    )
    db_session.add_all([page, button])
    db_session.commit()

    user, created = bootstrap(
        db_session,
        username="first-operator",
        password="pass1234",
        display_name="首位操作员",
        role_name="初始运营角色",
    )
    assert created is True
    assert user.username == "first-operator"
    assert len(user.roles) == 1
    role = user.roles[0]
    assert role.role_name == "初始运营角色"
    assert role.role_key == "admin"
    assert {menu.id for menu in role.menus} == {page.id, button.id}

    existing, created_again = bootstrap(
        db_session,
        username="first-operator",
        password="different-password",
        display_name="不应覆盖",
        role_name="不应新建",
    )
    assert created_again is False
    assert existing.id == user.id
    assert len(db_session.execute(select(User)).scalars().all()) == 1
    assert len(db_session.execute(select(Role)).scalars().all()) == 1

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "first-operator", "password": "pass1234"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role_keys"] == [role.role_key]
