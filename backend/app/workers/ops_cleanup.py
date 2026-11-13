"""运维档案回收站到期清理任务。

可由 cron 或部署平台定时执行：
    .venv/bin/python -m app.workers.ops_cleanup
"""

import argparse
import logging

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.ops.unit.deletion import purge_due_units

logger = logging.getLogger(__name__)


def run() -> int:
    """清理全部到期单位并返回实际清理数量。"""
    with SessionLocal() as db:
        return purge_due_units(db)


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="TraceHub 运维档案回收站清理")
    parser.add_argument("--dry-run", action="store_true", help="只打印执行信息，不实际删除")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if settings.debug else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if args.dry_run:
        print("dry-run：将清理所有 purge_after 已到期的运维档案单位")
        return

    purged = run()
    print(f"已清理 {purged} 个到期的运维档案单位")


if __name__ == "__main__":
    main()
