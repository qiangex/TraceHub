"""测试夹具。

测试直接打在 **PostgreSQL** 上：和开发、生产同一个方言，避免"测试库能过、线上才暴露"的差异。
用的是独立的 `tracehub_test` 库（不存在会自动建），每个用例开始前清空所有表并把自增归零，
所以用例之间互不影响，也不会碰到开发库的数据。

跑测试前先把库起起来：
    docker compose up -d postgres

换库用环境变量：
    TEST_DATABASE_URL=postgresql+psycopg://user:pw@host:5432/dbname uv run pytest
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.login_guard import reset_login_failures
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models import Dept, Menu, Project, Role, User
from app.services.system.menu import STATIC_ROUTES


def _default_test_database_url() -> str:
    """默认复用 .env 里的库连接，只把库名换成独立的测试库。

    凭据不再在夹具里另抄一份，所以改 `.env` 的库口令后 `make test` 仍然可用。
    """
    url = make_url(settings.database_url)
    return url.set(database=f"{url.database}_test").render_as_string(hide_password=False)


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", _default_test_database_url())


def _ensure_test_database() -> None:
    """测试库不存在就建一个。连的是 postgres 维护库，不会碰开发库。"""
    base_url, test_db = TEST_DATABASE_URL.rsplit("/", 1)
    admin_engine = create_engine(f"{base_url}/postgres", isolation_level="AUTOCOMMIT", future=True)
    try:
        with admin_engine.connect() as conn:
            exists = conn.execute(
                text("select 1 from pg_database where datname = :name"), {"name": test_db}
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{test_db}"'))
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """整个测试会话共用一个引擎；建表从模型来，schema 由测试自己保证。"""
    _ensure_test_database()
    engine = create_engine(TEST_DATABASE_URL, future=True)
    with engine.begin() as conn:
        # 测试库是专用库。先整体重建 schema，避免已删除功能的旧表继续挂在外键上。
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def _reset_database(engine: Engine) -> Iterator[None]:
    """等价于"每个用例一个干净的库"：清空表 + 自增归零。"""
    reset_login_failures()
    table_names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def db_session(engine: Engine, _reset_database) -> Iterator[Session]:
    """提供绑定测试引擎的数据库会话。"""
    with Session(engine, autoflush=False, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(db_session) -> Iterator[TestClient]:
    """提供覆盖数据库依赖的 FastAPI 测试客户端。"""
    def override_get_db():
        """让接口复用当前测试会话。"""
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db_session) -> User:
    """创建带全部菜单和按钮权限的管理员账号。"""
    dept = Dept(dept_name="测试总部", ancestors="0", order_num=0, status="0")
    admin_role = Role(
        role_name="超级管理员",
        role_key="admin",
        role_sort=1,
        data_scope="1",
        status="0",
    )
    for route_name, route in STATIC_ROUTES.items():
        admin_role.menus.append(
            Menu(
                menu_name=route_name,
                path=route["path"],
                route_name=route_name if route["component"] else None,
                component=route["component"] or None,
                menu_type="C" if route["component"] else "M",
                status="0",
            )
        )
    admin_role.menus.extend(
        Menu(menu_name=permission, menu_type="F", perms=permission, status="0")
        for permission in _ADMIN_BUTTON_PERMISSIONS
    )
    user = User(
        username="admin",
        display_name="管理员",
        email="admin@test.local",
        hashed_password=hash_password("tracehub!123"),
        dept=dept,
    )
    user.roles.append(admin_role)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


_ADMIN_BUTTON_PERMISSIONS = (
    "system:dept:add",
    "system:dept:edit",
    "system:dept:remove",
    "system:user:add",
    "system:user:edit",
    "system:user:remove",
    "system:role:add",
    "system:role:edit",
    "system:role:remove",
    "system:role:assign",
    "system:role:member",
    "system:menu:add",
    "system:menu:edit",
    "system:menu:remove",
    "ai:provider:add",
    "ai:provider:edit",
    "ai:provider:remove",
    "ai:provider:test",
    "ledger:item:add",
    "ledger:item:edit",
    "ledger:item:remove",
    "ledger:worklog:add",
    "ledger:worklog:edit",
    "ledger:worklog:remove",
    "ledger:attachment:add",
    "ledger:attachment:remove",
    "ledger:project:add",
    "ledger:project:edit",
    "ledger:project:remove",
    "system:tag:add",
    "system:tag:edit",
    "system:tag:remove",
    "library:document:upload",
    "library:document:edit",
    "library:document:remove",
    "library:link:add",
    "library:link:remove",
    "library:import:add",
    "library:import:retry",
    "library:import:commit",
    "ai:log:view",
    "ops:unit:add",
    "ops:unit:edit",
    "ops:unit:remove",
    "ops:unit:restore",
    "ops:unit:purge",
    "ops:unit:lock",
    "ops:unit:delete-approve",
    "ops:server:add",
    "ops:server:edit",
    "ops:server:remove",
    "ops:deployment:add",
    "ops:deployment:edit",
    "ops:deployment:remove",
    "ops:database:add",
    "ops:database:edit",
    "ops:database:remove",
    "ops:attachment:add",
    "ops:attachment:remove",
    "ops:secret:view",
    "ops:change:view",
    "ops:purge-record:view",
)


@pytest.fixture
def auth_headers(client, admin_user) -> dict[str, str]:
    """使用管理员账号登录并返回认证头。"""
    response = client.post("/api/v1/system/auth/login", json={"username": "admin", "password": "tracehub!123"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def project(db_session, admin_user) -> Project:
    """创建测试项目。"""
    project = Project(name="测试项目", owner_id=admin_user.id, dept_id=admin_user.dept_id)
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)
    return project
