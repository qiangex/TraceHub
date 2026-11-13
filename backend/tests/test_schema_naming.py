"""数据库表名与后端目录结构的回归检查。"""

import re
from pathlib import Path

import pytest

import app.models  # noqa: F401  让 Base.metadata 收集全部模型
from app.db.base import Base

APP_DIR = Path(__file__).resolve().parents[1] / "app"
ALLOWED_PREFIXES = ("sys_", "ledger_", "library_", "ai_", "ops_")
OLD_TABLES = {
    "items",
    "projects",
    "tags",
    "attachments",
    "worklogs",
    "update_logs",
    "item_tags",
    "ai_provider",
    "ai_call_log",
    "library_document_versions",
    "library_document_chunks",
    "library_document_events",
    "library_processing_jobs",
    "library_upload_drafts",
    "library_document_item_links",
    "document_import_tasks",
    "document_import_task_items",
}
OLD_MODEL_NAMES = {
    "DocumentImportTask",
    "DocumentImportTaskItem",
    "LibraryDocumentVersion",
    "LibraryDocumentChunk",
    "LibraryDocumentEvent",
    "LibraryUploadDraft",
    "LibraryProcessingJob",
}
OLD_FLAT_MODULES = {
    "api/v1/ai.py",
    "api/v1/attachments.py",
    "api/v1/auth.py",
    "api/v1/depts.py",
    "api/v1/imports.py",
    "api/v1/items.py",
    "api/v1/library.py",
    "api/v1/menus.py",
    "api/v1/projects.py",
    "api/v1/reminders.py",
    "api/v1/roles.py",
    "api/v1/tags.py",
    "api/v1/users.py",
    "api/v1/worklogs.py",
    "api/v1/search.py",
    "api/v1/stats.py",
    "models/attachment.py",
    "models/dept.py",
    "models/import_task.py",
    "models/item.py",
    "models/library.py",
    "models/menu.py",
    "models/project.py",
    "models/role.py",
    "models/tag.py",
    "models/update_log.py",
    "models/user.py",
    "models/worklog.py",
    "schemas/ai.py",
    "schemas/ai_provider.py",
    "schemas/auth.py",
    "schemas/dept.py",
    "schemas/document.py",
    "schemas/import_task.py",
    "schemas/item.py",
    "schemas/library.py",
    "schemas/menu.py",
    "schemas/project.py",
    "schemas/reminder.py",
    "schemas/role.py",
    "schemas/search.py",
    "schemas/stats.py",
    "schemas/tag.py",
    "schemas/user.py",
    "schemas/worklog.py",
    "services/ai_provider_service.py",
    "services/ai_setting_service.py",
    "services/attachment_service.py",
    "services/dept_service.py",
    "services/export_service.py",
    "services/import_tasks.py",
    "services/item_service.py",
    "services/library_service.py",
    "services/library/service.py",
    "services/menu_service.py",
    "services/project_service.py",
    "services/reminder_service.py",
    "services/role_service.py",
    "services/search_service.py",
    "services/stats_service.py",
    "services/search.py",
    "services/stats.py",
    "services/tag_service.py",
    "services/user_service.py",
    "services/worklog_service.py",
    "workers/library_inline.py",
    "workers/library_worker.py",
}
DOMAIN_PACKAGES = (
    "api/v1/ai",
    "api/v1/ledger",
    "api/v1/library",
    "api/v1/ops",
    "api/v1/system",
    "models/ai",
    "models/ledger",
    "models/library",
    "models/ops",
    "models/system",
    "schemas/ai",
    "schemas/ledger",
    "schemas/library",
    "schemas/ops",
    "schemas/system",
    "services/ai",
    "services/ledger",
    "services/library",
    "services/ops",
    "services/ops/unit",
    "services/system",
    "workers/library",
)
LIBRARY_SERVICE_MODULES = (
    "document.py",
    "event.py",
    "document_import.py",
    "import_task.py",
    "link.py",
    "preview.py",
    "upload.py",
    "version.py",
)


def test_table_names_use_domain_prefix_and_short_segments() -> None:
    """非系统表必须有域前缀，表名不超过 24 字符。"""
    table_names = set(Base.metadata.tables)

    assert not table_names & OLD_TABLES
    for table_name in table_names:
        assert table_name.startswith(ALLOWED_PREFIXES), table_name
        assert len(table_name) <= 24, table_name
        if not table_name.startswith("sys_"):
            assert len(table_name.split("_")) >= 2, table_name


def test_model_class_names_match_standardized_entities() -> None:
    """模型类名不能再回退到旧表名对应的长名称。"""
    model_names = {mapper.class_.__name__ for mapper in Base.registry.mappers}

    assert not model_names & OLD_MODEL_NAMES


def test_backend_modules_live_in_domain_packages() -> None:
    """模型、schema、service 和路由不再平铺在域目录根部。"""
    legacy_modules = sorted(path for path in OLD_FLAT_MODULES if (APP_DIR / path).exists())

    assert not legacy_modules


def test_library_services_are_split_by_entity() -> None:
    """资料库服务按实体拆分，禁止重新堆回单个 service.py。"""
    service_dir = APP_DIR / "services" / "library"
    missing_modules = sorted(name for name in LIBRARY_SERVICE_MODULES if not (service_dir / name).is_file())

    assert not missing_modules


def test_record_named_constants_do_not_return() -> None:
    """旧 `RECORD_*` 常量不能重新混进台账相关模块。"""
    offenders = sorted(
        str(path.relative_to(APP_DIR))
        for path in APP_DIR.rglob("*.py")
        if re.search(r"^\s*RECORD_[A-Z_]+\s*=", path.read_text(encoding="utf-8"), re.MULTILINE)
    )

    assert not offenders


def test_item_menu_constants_have_a_single_source() -> None:
    """记录菜单集合只在 core/menu_access.py 定义，路由文件不得各存一份。"""
    canonical_file = APP_DIR / "core" / "menu_access.py"
    constant_names = (
        "ITEM_READ_MENUS",
        "ITEM_DETAIL_MENUS",
        "ITEM_WRITE_MENUS",
        "ITEM_DETAIL_READ_MENUS",
    )
    offenders = sorted(
        str(path.relative_to(APP_DIR))
        for path in APP_DIR.rglob("*.py")
        if path != canonical_file
        and any(
            re.search(rf"^\s*{name}\s*=", path.read_text(encoding="utf-8"), re.MULTILINE)
            for name in constant_names
        )
    )

    assert not offenders


def test_permission_codes_are_centralized() -> None:
    """权限码只在 core/permissions.py 定义，路由和业务代码统一引用常量。"""
    canonical_file = APP_DIR / "core" / "permissions.py"
    pattern = re.compile(r"""["'](?:sys|system|ledger|library|ai|ops):[a-z_]+:[a-z_]+["']""")
    offenders = sorted(
        str(path.relative_to(APP_DIR))
        for path in APP_DIR.rglob("*.py")
        if path != canonical_file and pattern.search(path.read_text(encoding="utf-8"))
    )

    assert not offenders


def test_frontend_permission_codes_match_backend() -> None:
    """前后端权限码是镜像常量，名称和值必须完全一致。"""
    frontend_file = Path(__file__).resolve().parents[2] / "frontend" / "src" / "constants" / "permissions.ts"
    if not frontend_file.is_file():
        pytest.skip("前端源码不在当前测试上下文中")

    def parse_backend() -> dict[str, str]:
        """解析后端 schema 名称。"""
        text = (APP_DIR / "core" / "permissions.py").read_text(encoding="utf-8")
        return dict(re.findall(r'^(PERM_[A-Z0-9_]+) = "([^"]+)"', text, re.MULTILINE))

    def parse_frontend() -> dict[str, str]:
        """解析前端类型名称。"""
        text = frontend_file.read_text(encoding="utf-8")
        return dict(re.findall(r"^export const (PERM_[A-Z0-9_]+) = '([^']+)';", text, re.MULTILINE))

    assert parse_frontend() == parse_backend()


def test_domain_packages_are_explicit_python_packages() -> None:
    """域子包必须有 __init__.py，不依赖隐式命名空间包。"""
    missing_init = sorted(path for path in DOMAIN_PACKAGES if not (APP_DIR / path / "__init__.py").is_file())

    assert not missing_init
