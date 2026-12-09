"""测试夹具。

测试直接打在 **PostgreSQL** 上：和开发、生产同一个方言，避免"测试库能过、线上才暴露"的差异。
每次运行创建独立的 `tracehub_test_<随机后缀>` 库，结束时删除。每个用例开始前
清空这次运行的表并把自增归零。

在 .env 或环境变量中显式配置 TEST_DATABASE_URL，指向外部开发或测试实例。
"""

import re
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Connection, Engine, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.login_guard import reset_login_failures
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models import Dept, Menu, Project, Role, User
from app.services.system.menu import STATIC_ROUTES


def _test_database_urls(database_url: str, test_database_url: str | None) -> tuple[URL, URL]:
    """解析测试连接，将配置库名作为临时库的前缀。"""
    if not test_database_url:
        raise ValueError("必须显式配置 TEST_DATABASE_URL，指向独立测试库")
    app_url = make_url(database_url)
    try:
        url = make_url(test_database_url)
    except (ArgumentError, ValueError) as exc:
        raise ValueError("TEST_DATABASE_URL 格式不正确") from exc
    if url.drivername != "postgresql+psycopg" or not url.host or not url.username or "@" in url.host:
        raise ValueError("TEST_DATABASE_URL 必须使用 postgresql+psycopg 并包含有效的用户名和主机")
    prefix = url.database or ""
    if prefix == app_url.database or not re.fullmatch(r"[a-z][a-z0-9_]*_test", prefix):
        raise ValueError("TEST_DATABASE_URL 必须使用独立的、以 _test 结尾的数据库名")
    if {"dbname", "database"} & url.query.keys():
        raise ValueError("TEST_DATABASE_URL 的查询参数不得覆盖数据库名")
    name = f"{prefix[:30]}_{uuid4().hex}"
    return url.set(database="postgres"), url.set(database=name)


def _check_database(conn: Connection, expected: str) -> None:
    """执行数据库创建、清理或初始化前，验证 PostgreSQL 实际连接的库。"""
    if conn.scalar(text("SELECT current_database()")) != expected:
        raise RuntimeError("PostgreSQL 实际连接库与测试夹具预期不符")


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """创建本次 pytest 独占的数据库，结束后只删除本次建的库。"""
    admin_url, test_url = _test_database_urls(settings.database_url, settings.test_database_url)
    test_name = test_url.database
    assert test_name is not None
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            _check_database(conn, "postgres")
            conn.exec_driver_sql(f'CREATE DATABASE "{test_name}" TEMPLATE template0')
        try:
            test_engine = create_engine(test_url)
            try:
                with test_engine.begin() as conn:
                    _check_database(conn, test_name)
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
                    conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
                Base.metadata.create_all(test_engine)
                yield test_engine
            finally:
                test_engine.dispose()
        finally:
            with admin_engine.connect() as conn:
                _check_database(conn, "postgres")
                conn.exec_driver_sql(f'DROP DATABASE "{test_name}"')
    finally:
        admin_engine.dispose()


@pytest.fixture(autouse=True)
def _reset_database(engine: Engine) -> Iterator[None]:
    """等价于"每个用例一个干净的库"：清空表 + 自增归零。"""
    reset_login_failures()
    table_names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        assert engine.url.database is not None
        _check_database(conn, engine.url.database)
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
