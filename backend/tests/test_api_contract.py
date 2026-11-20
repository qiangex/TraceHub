"""前后端接口契约：前端调用的路径必须存在，后端也不能留下无人调用的路由。"""

import re
from importlib import import_module
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.main import app


@pytest.mark.parametrize(
    ("module", "schema", "fields"),
    [
        ("ledger.item", "ItemUpdate", "title type status priority"),
        ("ledger.project", "ProjectUpdate", "name status sort_order"),
        ("ledger.worklog", "WorklogUpdate", "work_date days kind"),
        ("ledger.tag", "TagUpdate", "name color"),
        ("system.dept", "DeptUpdate", "dept_name order_num status"),
        ("system.menu", "MenuUpdate", "menu_name order_num is_cache menu_type visible status"),
        ("system.role", "RoleUpdate", "role_name role_sort status"),
        ("system.user", "UserUpdate", "display_name is_active"),
        ("ops.unit", "OpsUnitUpdate", "name unit_type status"),
        ("ops.server", "OpsServerUpdate", "name environment_type server_type host ssh_port status"),
        ("ops.database", "OpsDatabaseUpdate", "name db_type host port database_name status"),
        ("ops.deployment", "OpsDeploymentUpdate", "app_name status"),
        ("library.document", "LibraryDocumentUpdate", "title category"),
        ("ai.provider", "AiProviderUpdate", "name provider_type base_url timeout_seconds max_tokens is_active"),
        ("ai.setting", "AiSettingUpdate", "total_timeout_seconds log_capture_bodies log_body_max_chars"),
    ],
)
def test_patch_rejects_null_but_allows_omission(module, schema, fields):
    """必填业务字段可省略更新，但显式 null 在进入数据库前被拒绝。"""
    model = getattr(import_module(f"app.schemas.{module}"), schema)
    assert model().model_dump(exclude_unset=True) == {}
    for field in fields.split():
        with pytest.raises(ValidationError) as error:
            model.model_validate({field: None})
        assert error.value.errors()[0]["loc"] == (field,)


def test_patch_null_returns_422_and_nullable_fields_clear(client, auth_headers):
    """HTTP PATCH 的无效空值不产生部分更新，合法可空字段仍可清除。"""
    created = client.post(
        "/api/v1/ledger/items", json={"title": "空值校验", "description": "原内容"}, headers=auth_headers
    )
    assert created.status_code == 201
    path = f"/api/v1/ledger/items/{created.json()['id']}"
    rejected = client.patch(path, json={"title": None, "description": "不应保存"}, headers=auth_headers)
    assert rejected.status_code == 422
    assert client.get(path, headers=auth_headers).json()["description"] == "原内容"
    updated = client.patch(path, json={"description": None}, headers=auth_headers)
    assert updated.status_code == 200
    assert updated.json()["title"] == "空值校验"
    assert updated.json()["description"] is None


FRONTEND_API_DIR = Path(__file__).resolve().parents[2] / "frontend" / "src" / "service" / "api"


def _normalize(path: str) -> str:
    """规范化路由路径以便前后端比较。"""
    return re.sub(r"\$\{[^}]+\}|\{[^}]+\}", "{p}", path)


def _frontend_calls() -> set[tuple[str, str]]:
    """从前端 service 中提取请求路径。"""
    calls: set[tuple[str, str]] = set()
    for file in sorted(FRONTEND_API_DIR.glob("*.ts")):
        current_url: str | None = None
        for line in file.read_text(encoding="utf-8").splitlines():
            url_match = re.search(r"url:\s*(['\"`])(.*?)\1", line)
            if url_match:
                if current_url:
                    calls.add((current_url, "GET"))
                current_url = url_match.group(2)

            method_match = re.search(r"method:\s*['\"](\w+)['\"]", line)
            if method_match and current_url:
                calls.add((current_url, method_match.group(1).upper()))
                current_url = None

        if current_url:
            calls.add((current_url, "GET"))

    return {
        (method, _normalize(f"/api/v1{url}"))
        for url, method in calls
        if url.startswith("/")
    }


def _backend_routes() -> set[tuple[str, str]]:
    """提取后端业务路由。"""
    routes: set[tuple[str, str]] = set()
    for path, operations in app.openapi()["paths"].items():
        for method in operations:
            routes.add((method.upper(), _normalize(path)))
    return routes


def test_frontend_service_paths_exist_in_backend() -> None:
    """验证前端使用的业务接口都存在于后端。"""
    if not FRONTEND_API_DIR.is_dir():
        pytest.skip("前端源码不在当前测试上下文中")

    missing = sorted(_frontend_calls() - _backend_routes())
    assert not missing, f"前端调用了不存在的接口: {missing}"


def test_backend_has_no_unused_business_routes() -> None:
    """验证后端没有未被前端调用的业务路由。"""
    if not FRONTEND_API_DIR.is_dir():
        pytest.skip("前端源码不在当前测试上下文中")

    unused = sorted(_backend_routes() - _frontend_calls() - {("GET", "/health")})
    assert not unused, f"后端存在没有前端调用的业务接口: {unused}"
