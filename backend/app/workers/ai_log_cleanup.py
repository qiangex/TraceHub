"""由部署平台定期清理过期的 AI 调用正文。"""

from app.db.session import SessionLocal
from app.services.ai.call_log import clear_expired_call_log_bodies


def main() -> None:
    """清理到期正文并输出影响数量。"""
    with SessionLocal() as db:
        cleared = clear_expired_call_log_bodies(db)
    print(f"已清理 {cleared} 条 AI 调用记录的正文")


if __name__ == "__main__":
    main()
