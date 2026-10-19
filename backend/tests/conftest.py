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
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models import Project, Role, User, UserRole

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://tracehub:tracehub@127.0.0.1:55432/tracehub_test",
)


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
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def _reset_database(engine: Engine) -> Iterator[None]:
    """等价于"每个用例一个干净的库"：清空表 + 自增归零。"""
    table_names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def db_session(engine: Engine, _reset_database) -> Iterator[Session]:
    with Session(engine, autoflush=False, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(db_session) -> Iterator[TestClient]:
    def override_get_db():
        yield db_session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def admin_user(db_session) -> User:
    admin_role = Role(
        role_name="超级管理员",
        role_key=str(UserRole.ADMIN),
        role_sort=1,
        data_scope="1",
        status="0",
        is_builtin=True,
    )
    user = User(
        username="admin",
        display_name="管理员",
        email="admin@test.local",
        hashed_password=hash_password("admin123"),
    )
    user.roles.append(admin_role)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def auth_headers(client, admin_user) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def project(db_session, admin_user) -> Project:
    project = Project(name="测试项目", owner_id=admin_user.id)
    db_session.add(project)
    db_session.commit()
    db_session.refresh(project)
    return project
