"""清空并重新初始化 DATABASE_URL 指向的 PostgreSQL 数据库。"""

import argparse
import os
import sys
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Connection, make_url
from sqlalchemy.exc import SQLAlchemyError

from alembic import command
from app.core.config import settings

SYSTEM_DATABASES = {"postgres", "template0", "template1"}


def validate_database_name(database: str | None) -> str:
    """拒绝 PostgreSQL 系统数据库。"""
    if not database or database in SYSTEM_DATABASES:
        raise ValueError("DATABASE_URL 不能指向 PostgreSQL 系统数据库")
    return database


def validate_prerequisites(environment: str, initial_admin_password: str | None) -> None:
    """确认生产重建后能够完成管理员初始化。"""
    if environment == "production" and not initial_admin_password:
        raise RuntimeError("生产环境重建数据库前必须设置 TRACEHUB_INITIAL_ADMIN_PASSWORD")


def require_confirmation(database: str, target: str, confirm: str | None) -> None:
    """要求显式确认目标数据库。"""
    if confirm is not None:
        if confirm != database:
            raise ValueError("--confirm 必须等于目标数据库名")
        return
    if not sys.stdin.isatty():
        raise RuntimeError("非交互环境必须提供 --confirm <数据库名>")
    entered = input(f"将永久删除并重建数据库 {target}。请输入数据库名 {database} 确认：")
    if entered != database:
        raise ValueError(f"数据库名不匹配，已取消（需要输入 {database}）")


def reset_url(target: URL) -> URL:
    """构造连接目标数据库的地址。"""
    admin = make_url(os.getenv("DATABASE_ADMIN_URL")) if os.getenv("DATABASE_ADMIN_URL") else target
    if admin.drivername != target.drivername:
        raise ValueError("DATABASE_ADMIN_URL 必须使用 postgresql+psycopg")
    if (admin.host or "").lower() != (target.host or "").lower() or (admin.port or 5432) != (target.port or 5432):
        raise ValueError("DATABASE_ADMIN_URL 必须与 DATABASE_URL 指向同一 PostgreSQL 实例")
    return admin.set(database=target.database)


def list_tables(connection: Connection) -> list[tuple[str, str]]:
    """列出 public schema 中非扩展拥有的表及所有者。"""
    rows = connection.execute(
        text(
            """
            SELECT c.relname, pg_get_userbyid(c.relowner)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relkind IN ('r', 'p')
              AND NOT EXISTS (
                  SELECT 1
                  FROM pg_depend d
                  WHERE d.classid = 'pg_class'::regclass
                    AND d.objid = c.oid
                    AND d.deptype = 'e'
              )
            ORDER BY c.relname
            """
        )
    ).all()
    return [(row[0], row[1]) for row in rows]


def reset_database(confirm: str | None) -> None:
    """删除目标应用表并重新执行初始化迁移。"""
    target = make_url(settings.database_url)
    database = validate_database_name(target.database)
    validate_prerequisites(settings.environment, settings.initial_admin_password)
    require_confirmation(database, f"{target.host}:{target.port or 5432}/{database}", confirm)

    engine = create_engine(reset_url(target), future=True)
    try:
        with engine.begin() as connection:
            current_user, is_super = connection.execute(
                text(
                    """
                    SELECT current_user, rolsuper
                    FROM pg_roles
                    WHERE rolname = current_user
                    """
                )
            ).one()
            tables = list_tables(connection)
            for _, owner in tables:
                can_drop = is_super or owner == current_user or connection.execute(
                    text("SELECT pg_has_role(current_user, :owner, 'USAGE')"),
                    {"owner": owner},
                ).scalar_one()
                if not can_drop:
                    raise RuntimeError("当前数据库账号不是所有目标表的所有者，无法清理；请使用 DATABASE_ADMIN_URL")
            target_user = target.username
            if not target_user or connection.execute(
                text("SELECT 1 FROM pg_roles WHERE rolname = :username"),
                {"username": target_user},
            ).scalar_one_or_none() is None:
                raise RuntimeError("DATABASE_URL 指定的数据库用户不存在")
            if not connection.execute(
                text("SELECT has_schema_privilege(:username, 'public', 'CREATE')"),
                {"username": target_user},
            ).scalar_one():
                raise RuntimeError("DATABASE_URL 用户没有 public schema 建表权限")

            preparer = connection.dialect.identifier_preparer
            for table, _ in tables:
                connection.exec_driver_sql(f"DROP TABLE IF EXISTS {preparer.quote(table)} CASCADE")
    except SQLAlchemyError as exc:
        raise RuntimeError("数据库连接或权限错误，请检查 DATABASE_URL、DATABASE_ADMIN_URL 和数据库权限") from exc
    finally:
        engine.dispose()

    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    print(f"数据库 {database} 已清空应用表并完成初始化")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="删除并重新初始化 DATABASE_URL 指向的数据库")
    parser.add_argument("--confirm", metavar="DATABASE", help="非交互确认，值必须等于目标数据库名")
    args = parser.parse_args(argv)
    try:
        reset_database(args.confirm)
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(f"错误：{exc}") from exc


if __name__ == "__main__":
    main()
