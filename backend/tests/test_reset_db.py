"""数据库重置命令的安全校验。"""

import sys

import pytest

from app.reset_db import require_confirmation, validate_database_name, validate_prerequisites


def test_reset_rejects_system_database() -> None:
    for database in ("postgres", "template0", "template1", None):
        with pytest.raises(ValueError, match="系统数据库"):
            validate_database_name(database)


def test_reset_rejects_wrong_confirmation() -> None:
    with pytest.raises(ValueError, match="--confirm"):
        require_confirmation("tracehub", "db.example.com:5432/tracehub", "other")


def test_reset_requires_confirm_without_tty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False)

    with pytest.raises(RuntimeError, match="--confirm"):
        require_confirmation("tracehub", "db.example.com:5432/tracehub", None)


def test_reset_prompt_names_database(monkeypatch: pytest.MonkeyPatch) -> None:
    prompts: list[str] = []
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: prompts.append(prompt) or "tracehub")

    require_confirmation("tracehub", "127.0.0.1:5432/tracehub", None)

    assert prompts == ["将永久删除并重建数据库 127.0.0.1:5432/tracehub。请输入数据库名 tracehub 确认："]


def test_reset_requires_initial_admin_password_in_production() -> None:
    with pytest.raises(RuntimeError, match="TRACEHUB_INITIAL_ADMIN_PASSWORD"):
        validate_prerequisites("production", None)

    validate_prerequisites("production", "x" * 16)
