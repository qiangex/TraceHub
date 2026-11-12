"""前后端接口契约：前端调用的路径必须存在，后端也不能留下无人调用的路由。"""

import re
from pathlib import Path

import pytest

from app.main import app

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
