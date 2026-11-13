#!/usr/bin/env python3
"""检查目录分层、命名、路由与前端结构规范，防止整改后再次退化。"""

import ast
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_SRC = ROOT / "frontend/src"
BACKEND_APP = ROOT / "backend/app"

SINGLE_LETTER_EXEMPTIONS = {"_", "i", "e", "x", "y"}

DOMAIN_TABLE_PREFIXES = {
    "system": "sys_",
    "ledger": "ledger_",
    "library": "library_",
    "ai": "ai_",
    "ops": "ops_",
}

DOMAIN_MODEL_PREFIXES = {
    "system": (),
    "ledger": (),
    "library": ("Library",),
    "ai": ("Ai",),
    "ops": ("Ops",),
}

SCHEMA_ROLE_SUFFIXES = (
    "Base",
    "Create",
    "Update",
    "Out",
    "Detail",
    "Brief",
    "Node",
    "Option",
    "Options",
    "Request",
    "Response",
    "Result",
    "Row",
    "Entry",
    "Group",
    "Hit",
    "Image",
    "Column",
    "Delete",
    "Stats",
    "Summary",
    "Page",
    "Message",
)

GENERIC_SCHEMA_NAMES = {
    "Base",
    "Create",
    "Update",
    "Out",
    "Detail",
    "Brief",
    "Request",
    "Response",
    "Result",
    "Payload",
    "Data",
    "Schema",
    "Model",
}

ROUTE_PLURAL_EXEMPTIONS = {"auth.py", "shared.py"}
ROUTE_PATH_MATCH_EXEMPTIONS = {"capabilities.py", "shared.py"}
NON_ROUTER_API_FILES = {"__init__.py", "router.py", "shared.py"}

PAGE_COMPONENT_PREFIXES = {
    "inbox": ("inbox-",),
    "ledger/board": ("board-",),
    "ledger/item": ("item-",),
    "ledger/items": ("items-",),
    "ledger/projects": ("project-",),
    "library/document": ("library-document-",),
    "library/documents": ("document-",),
    "library/imports": ("import-",),
    "ops/unit": ("ops-unit-",),
    "ops/units": ("ops-units-",),
    "search": ("search-",),
    "summary/worklogs": ("worklog-",),
    "system/ai/logs": ("call-log-",),
    "system/ai/models": ("ai-", "provider-"),
    "system/dept": ("dept-",),
    "system/menu": ("menu-",),
    "system/role": ("role-",),
    "system/tag": ("tag-",),
    "system/user": ("user-",),
}


def _pascal_case(stem: str) -> str:
    """把 kebab-case 文件名转换为组件名。"""
    return "".join(part.capitalize() for part in re.split(r"[-_.]", stem) if part)


def _node_name(node: ast.expr) -> str | None:
    """读取 AST 节点表示的名称。"""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _node_name(node.value)
    return None


def _string_value(node: ast.expr | None) -> str | None:
    """读取字符串常量。"""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _keyword_string(call: ast.Call, name: str) -> str | None:
    """读取函数调用中的字符串关键字参数。"""
    for keyword in call.keywords:
        if keyword.arg == name:
            return _string_value(keyword.value)
    return None


def _snake_from_pascal(name: str) -> str:
    """把 PascalCase 名称转换为 snake_case。"""
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _pluralize(name: str) -> str:
    """按常见英文规则生成资源复数。"""
    if re.search(r"[^aeiou]y$", name):
        return f"{name[:-1]}ies"
    if name.endswith(("s", "x", "z", "ch", "sh")):
        return f"{name}es"
    return f"{name}s"


def _class_string_attribute(node: ast.ClassDef, name: str) -> str | None:
    """读取类体中的字符串常量属性。"""
    for statement in node.body:
        if not isinstance(statement, (ast.Assign, ast.AnnAssign)):
            continue
        targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
        if not any(isinstance(target, ast.Name) and target.id == name for target in targets):
            continue
        return _string_value(statement.value)
    return None


def _validate_table_name(table: str, domain: str, relative: Path, lineno: int) -> list[str]:
    """检查表名的域前缀、分段格式和长度。"""
    errors: list[str] = []
    prefix = DOMAIN_TABLE_PREFIXES[domain]

    if not table.startswith(prefix):
        errors.append(f"{relative}:{lineno}：表名 {table!r} 必须使用 {prefix} 前缀")
    if len(table) > 24:
        errors.append(f"{relative}:{lineno}：表名 {table!r} 超过 24 个字符")

    suffix = table[len(prefix) :]
    if not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z][a-z0-9]*)?", suffix):
        errors.append(
            f"{relative}:{lineno}：表名 {table!r} 必须是 <域前缀>_<实体> 或 "
            "<域前缀>_<实体>_<限定词> 的 snake_case"
        )

    return errors


def _component_name(text: str) -> str | None:
    """读取 defineOptions 中声明的组件名。"""
    match = re.search(r"defineOptions\(\s*\{.*?\bname:\s*['\"]([^'\"]+)", text, re.S)
    return match.group(1) if match else None


def check_top_level_modules() -> list[str]:
    rules = {
        "backend/app/api/v1": {"__init__.py"},
        "backend/app/models": {"__init__.py", "enums.py", "types.py"},
        "backend/app/schemas": {"__init__.py", "common.py"},
        "backend/app/services": {"__init__.py"},
    }
    errors: list[str] = []

    for directory, allowed in rules.items():
        path = ROOT / directory
        for entry in sorted(path.iterdir()):
            if entry.is_file() and entry.name not in allowed:
                errors.append(f"{directory}/{entry.name}：业务模块必须放入域目录")

    return errors


def check_backend_naming() -> list[str]:
    errors: list[str] = []
    snake_case = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*\.py$")
    function_name = re.compile(r"^(?:__[a-z0-9_]+__|_?[a-z][a-z0-9]*(?:_[a-z0-9]+)*)$")
    class_name = re.compile(r"^_?[A-Z][A-Za-z0-9]*$")

    for path in sorted(BACKEND_APP.rglob("*.py")):
        relative = path.relative_to(ROOT)
        if path.name != "__init__.py" and not snake_case.fullmatch(path.name):
            errors.append(f"{relative}：Python 模块名必须使用 snake_case")

        tree = ast.parse(path.read_text(encoding="utf-8"))
        defined = _top_level_names(tree)

        for name, lineno in _single_letter_names(tree):
            errors.append(f"{relative}:{lineno}：变量名 {name!r} 含义不清，请改用完整名称")

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not function_name.fullmatch(node.name):
                errors.append(f"{relative}:{node.lineno}：函数名 {node.name!r} 必须使用 snake_case")
            if isinstance(node, ast.ClassDef) and not class_name.fullmatch(node.name):
                errors.append(f"{relative}:{node.lineno}：类名 {node.name!r} 必须使用 PascalCase")

        for name in _undefined_exports(tree, defined):
            errors.append(f"{relative}：__all__ 导出了未定义的名称 {name}")

    return errors


def check_model_naming() -> list[str]:
    """检查模型文件、ORM 类名和数据库表名的对应关系。"""
    errors: list[str] = []
    models_dir = BACKEND_APP / "models"

    for domain, prefix in DOMAIN_TABLE_PREFIXES.items():
        domain_dir = models_dir / domain
        for path in sorted(domain_dir.glob("*.py")):
            if path.name == "__init__.py":
                continue

            relative = path.relative_to(ROOT)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            entities: set[str] = set()
            orm_classes: list[ast.ClassDef] = []

            for node in tree.body:
                if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                    call = node.value
                    if isinstance(call.func, ast.Name) and call.func.id == "Table" and call.args:
                        table = _string_value(call.args[0])
                        if table:
                            errors.extend(_validate_table_name(table, domain, relative, node.lineno))

                if not isinstance(node, ast.ClassDef):
                    continue
                if not any(_node_name(base) == "Base" for base in node.bases):
                    continue

                orm_classes.append(node)
                entity = _snake_from_pascal(node.name)
                for ignored_prefix in DOMAIN_MODEL_PREFIXES[domain]:
                    class_prefix = _snake_from_pascal(ignored_prefix)
                    if entity.startswith(f"{class_prefix}_"):
                        entity = entity[len(class_prefix) + 1 :]
                        break
                entities.add(entity)

                table = _class_string_attribute(node, "__tablename__")
                if not table:
                    errors.append(f"{relative}:{node.lineno}：ORM 类 {node.name} 必须声明 __tablename__")
                    continue

                errors.extend(_validate_table_name(table, domain, relative, node.lineno))
                table_entity = table[len(prefix) :]
                expected_entity = entity if domain == "system" else _pluralize(entity)
                if table_entity != expected_entity:
                    errors.append(
                        f"{relative}:{node.lineno}：表名 {table!r} 与模型 {node.name} 不一致，"
                        f"应为 {prefix}{expected_entity}"
                    )

            if orm_classes and path.stem not in entities:
                expected = " / ".join(f"{entity}.py" for entity in sorted(entities))
                errors.append(f"{relative}：模型文件名必须对应至少一个实体，候选为 {expected}")

    return errors


def check_schema_naming() -> list[str]:
    """检查 Pydantic schema 类名是否使用标准角色后缀。"""
    errors: list[str] = []

    for path in sorted((BACKEND_APP / "schemas").rglob("*.py")):
        if path.name == "__init__.py":
            continue

        relative = path.relative_to(ROOT)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            if node.name in GENERIC_SCHEMA_NAMES:
                errors.append(f"{relative}:{node.lineno}：schema 类名 {node.name!r} 含义过于宽泛")
            if not node.name.endswith(SCHEMA_ROLE_SUFFIXES):
                suffixes = " / ".join(SCHEMA_ROLE_SUFFIXES)
                errors.append(
                    f"{relative}:{node.lineno}：schema 类名 {node.name!r} 必须以 {suffixes} 之一结尾"
                )

    return errors


def _validate_route_path(path: str, relative: Path, lineno: int, label: str) -> list[str]:
    """检查 URL 字面量是否为 kebab-case，路径参数是否为 snake_case。"""
    errors: list[str] = []
    for segment in path.split("/"):
        if not segment:
            continue
        if segment.startswith("{") and segment.endswith("}"):
            parameter = segment[1:-1]
            if not re.fullmatch(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*", parameter) or len(parameter) == 1:
                errors.append(f"{relative}:{lineno}：{label} 的路径参数 {segment} 必须使用完整 snake_case")
            continue
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", segment):
            errors.append(f"{relative}:{lineno}：{label} 的路径段 {segment!r} 必须使用 kebab-case")
    return errors


def check_api_naming() -> list[str]:
    """检查路由文件、资源名、URL 和域路由聚合。"""
    errors: list[str] = []
    api_dir = BACKEND_APP / "api/v1"

    for domain in DOMAIN_TABLE_PREFIXES:
        domain_dir = api_dir / domain
        router_file = domain_dir / "router.py"
        route_modules = {
            path.stem
            for path in domain_dir.glob("*.py")
            if path.name not in NON_ROUTER_API_FILES
        }

        for path in sorted(domain_dir.glob("*.py")):
            if path.name in {"__init__.py", "router.py", "shared.py"}:
                continue

            relative = path.relative_to(ROOT)
            if path.name not in ROUTE_PLURAL_EXEMPTIONS and not path.stem.endswith("s"):
                errors.append(f"{relative}：资源路由文件必须使用复数 snake_case 名称")

            tree = ast.parse(path.read_text(encoding="utf-8"))
            prefixes: list[tuple[str, int]] = []
            route_paths: list[tuple[str, int]] = []

            for node in tree.body:
                if isinstance(node, (ast.Assign, ast.AnnAssign)):
                    value = node.value
                    if not isinstance(value, ast.Call):
                        continue
                    if not isinstance(value.func, ast.Name) or value.func.id != "APIRouter":
                        continue
                    prefix = _keyword_string(value, "prefix")
                    if prefix:
                        prefixes.append((prefix, node.lineno))

                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for decorator in node.decorator_list:
                    if not isinstance(decorator, ast.Call):
                        continue
                    if not isinstance(decorator.func, ast.Attribute):
                        continue
                    if not isinstance(decorator.func.value, ast.Name) or decorator.func.value.id != "router":
                        continue
                    route_path = _string_value(decorator.args[0]) if decorator.args else None
                    if route_path is None:
                        route_path = _keyword_string(decorator, "path")
                    if route_path is not None:
                        route_paths.append((route_path, decorator.lineno))

            for prefix, lineno in prefixes:
                errors.extend(_validate_route_path(prefix, relative, lineno, "APIRouter prefix"))
            for route_path, lineno in route_paths:
                errors.extend(_validate_route_path(route_path, relative, lineno, "路由路径"))

            expected_resource = path.stem.replace("_", "-")
            literal_segments = {
                segment
                for value, _ in [*prefixes, *route_paths]
                for segment in value.split("/")
                if segment and not (segment.startswith("{") and segment.endswith("}"))
            }
            if path.name not in ROUTE_PATH_MATCH_EXEMPTIONS and expected_resource not in literal_segments:
                errors.append(
                    f"{relative}：路由文件 {path.name!r} 必须在 APIRouter prefix 或路由路径中"
                    f"包含资源段 {expected_resource!r}"
                )

        if not router_file.is_file():
            errors.append(f"{router_file.relative_to(ROOT)}：缺少域路由聚合文件")
            continue

        included = set(
            re.findall(r"include_router\(\s*(\w+)\.router", router_file.read_text(encoding="utf-8"))
        )
        missing = sorted(route_modules - included)
        stale = sorted(included - route_modules)
        if missing:
            errors.append(f"{router_file.relative_to(ROOT)}：未聚合路由模块 {', '.join(missing)}")
        if stale:
            errors.append(f"{router_file.relative_to(ROOT)}：聚合了不存在的路由模块 {', '.join(stale)}")

    v1_router = api_dir / "__init__.py"
    included_domains = set(
        re.findall(r"include_router\(\s*(\w+)\.router", v1_router.read_text(encoding="utf-8"))
    )
    missing_domains = sorted(set(DOMAIN_TABLE_PREFIXES) - included_domains)
    if missing_domains:
        errors.append(f"{v1_router.relative_to(ROOT)}：未聚合业务域 {', '.join(missing_domains)}")

    return errors


def _top_level_names(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.Import):
            names.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names.update(target.id for target in targets if isinstance(target, ast.Name))
    return names


def _single_letter_names(tree: ast.Module) -> list[tuple[str, int]]:
    names: set[tuple[str, int]] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            arguments = [
                *node.args.posonlyargs,
                *node.args.args,
                *node.args.kwonlyargs,
                node.args.vararg,
                node.args.kwarg,
            ]
            for argument in arguments:
                if argument and len(argument.arg) == 1 and argument.arg not in SINGLE_LETTER_EXEMPTIONS:
                    names.add((argument.arg, argument.lineno))
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            if len(node.id) == 1 and node.id not in SINGLE_LETTER_EXEMPTIONS:
                names.add((node.id, node.lineno))
    return sorted(names, key=lambda entry: (entry[1], entry[0]))


def _undefined_exports(tree: ast.Module, defined: set[str]) -> list[str]:
    exports: list[str] = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if not any(isinstance(target, ast.Name) and target.id == "__all__" for target in node.targets):
            continue
        if not isinstance(node.value, (ast.List, ast.Tuple)):
            return []
        exports = [
            element.value
            for element in node.value.elts
            if isinstance(element, ast.Constant) and isinstance(element.value, str)
        ]
    return [name for name in exports if name not in defined]


def check_frontend_styles() -> list[str]:
    errors: list[str] = []
    views = ROOT / "frontend/src/views"
    pages = ROOT / "frontend/src/styles/pages"

    for entry in sorted(pages.iterdir()):
        if entry.is_file():
            errors.append(
                f"{entry.relative_to(ROOT)}：页面样式必须放在 styles/pages/<域>/ 下"
            )

    for entry in sorted(views.rglob("*.css")):
        errors.append(f"{entry.relative_to(ROOT)}：页面样式不能放在 views/ 下")

    return errors


def check_component_names() -> list[str]:
    errors: list[str] = []
    shared_components = list((FRONTEND_SRC / "components").rglob("*.vue"))
    page_components = [
        path
        for path in (FRONTEND_SRC / "views").rglob("*.vue")
        if "components" in path.parts
    ]
    component_files = [*shared_components, *page_components]

    by_name: dict[str, list[Path]] = defaultdict(list)
    for path in component_files:
        by_name[path.name].append(path)

    for name, paths in sorted(by_name.items()):
        if len(paths) < 2:
            continue
        locations = "、".join(str(path.relative_to(ROOT)) for path in sorted(paths))
        errors.append(f"{name} 重名，自动导入会冲突：{locations}")

    for path in component_files:
        actual_name = _component_name(path.read_text(encoding="utf-8"))
        expected_name = _pascal_case(path.stem)
        if actual_name is None:
            errors.append(f"{path.relative_to(ROOT)}：组件必须声明 defineOptions.name")
        elif actual_name != expected_name:
            errors.append(
                f"{path.relative_to(ROOT)}：组件名 {actual_name} 与文件名对应的 {expected_name} 不一致"
            )

    views = FRONTEND_SRC / "views"
    for path in page_components:
        relative = path.relative_to(views)
        page_key = "/".join(relative.parts[:-2])
        allowed_prefixes = PAGE_COMPONENT_PREFIXES.get(page_key)
        if allowed_prefixes is None:
            errors.append(f"{path.relative_to(ROOT)}：未登记页面组件前缀，请补充 PAGE_COMPONENT_PREFIXES")
            continue
        if not path.name.startswith(allowed_prefixes):
            expected = " / ".join(f"{prefix}*.vue" for prefix in allowed_prefixes)
            errors.append(f"{path.relative_to(ROOT)}：页面私有组件必须以 {expected} 命名")

    return errors


def check_service_action_names() -> list[str]:
    errors: list[str] = []
    service_dir = FRONTEND_SRC / "service/api"

    for path in sorted(service_dir.glob("*.ts")):
        text = path.read_text(encoding="utf-8")
        matches = list(re.finditer(r"export\s+(?:async\s+)?function\s+(\w+)", text))
        for index, match in enumerate(matches):
            name = match.group(1)
            body = text[match.start() : matches[index + 1].start() if index + 1 < len(matches) else len(text)]
            method_match = re.search(r"method:\s*['\"](\w+)['\"]", body)
            method = method_match.group(1).lower() if method_match else None

            if method == "get" and not name.startswith(("fetch", "download", "export", "refresh")):
                errors.append(
                    f"{path.relative_to(ROOT)}::{name}：GET 接口函数应以 fetch/download/export/refresh 开头"
                )
            if method and method != "get" and name.startswith("fetch"):
                errors.append(f"{path.relative_to(ROOT)}::{name}：{method.upper()} 动作不应使用 fetch 前缀")

    return errors


def main() -> int:
    errors = [
        *check_top_level_modules(),
        *check_backend_naming(),
        *check_model_naming(),
        *check_schema_naming(),
        *check_api_naming(),
        *check_frontend_styles(),
        *check_component_names(),
        *check_service_action_names(),
    ]

    if errors:
        print("结构检查未通过：", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1

    print("结构检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
