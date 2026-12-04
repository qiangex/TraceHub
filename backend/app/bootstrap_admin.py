"""通过交互终端初始化生产管理员。"""

from getpass import getpass

from app.db.session import SessionLocal
from app.services.system.user import bootstrap_admin


def main() -> None:
    """交互输入密码，避免通过命令行参数传入口令。"""
    password = getpass("管理员密码：")
    if getpass("再次输入管理员密码：") != password:
        raise SystemExit("两次输入的密码不一致")
    with SessionLocal() as db:
        try:
            bootstrap_admin(db, password)
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc
    print("管理员已初始化")


if __name__ == "__main__":
    main()
