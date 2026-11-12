#!/usr/bin/env python3
"""检查目录分层与命名规范，防止结构整改后再次退化。"""

import ast
from collections import defaultdict
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
FRONTEND_SRC = ROOT / "frontend/src"
BACKEND_APP = ROOT / "backend/app"

SINGLE_LETTER_EXEMPTIONS = {"_", "i", "e", "x", "y"}

PAGE_COMPONENT_PREFIXES = {
    "inbox": ("inbox-",),
    "ledger/board": ("board-",),
    "ledger/item": ("item-",),
    "ledger/items": ("items-",),
    "ledger/projects": ("project-",),
    "library/document": ("library-document-",),
    "library/documents": ("document-",),
    "library/imports": ("import-",),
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

    for path in sorted(BACKEND_APP.rglob("*.py")):
        relative = path.relative_to(ROOT)
        if path.name != "__init__.py" and not snake_case.fullmatch(path.name):
            errors.append(f"{relative}：Python 模块名必须使用 snake_case")

        tree = ast.parse(path.read_text(encoding="utf-8"))
        defined = _top_level_names(tree)

        for name, lineno in _single_letter_names(tree):
            errors.append(f"{relative}:{lineno}：变量名 {name!r} 含义不清，请改用完整名称")

        for name in _undefined_exports(tree, defined):
            errors.append(f"{relative}：__all__ 导出了未定义的名称 {name}")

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
