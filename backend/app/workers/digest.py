"""生成周期报表并落盘，供人工确认后发出。

用法：
    .venv/bin/python -m app.workers.digest --days 7
    .venv/bin/python -m app.workers.digest --days 7 --project-id 1
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.ai import build_weekly_report

REPORT_DIR = Path("data/reports")


def generate(
    days: int | None = None,
    project_id: int | None = None,
) -> Path:
    """生成周期报表文件。"""
    days = days or 7
    with SessionLocal() as db:
        report = build_weekly_report(db, days=days, project_id=project_id)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    suffix = f"-project{project_id}" if project_id else ""
    path = REPORT_DIR / f"digest-{stamp}{suffix}.json"
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    markdown = REPORT_DIR / f"digest-{stamp}{suffix}.md"
    lines = [f"# 周期报表（近 {days} 天）", "", report["text"], ""]
    for title, entries in report["sections"].items():
        if entries:
            lines.append(f"## {title}")
            lines.extend(f"- {entry}" for entry in entries)
            lines.append("")
    markdown.write_text("\n".join(lines), encoding="utf-8")
    return markdown


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="生成 TraceHub 周期报表")
    parser.add_argument("--days", type=int, default=7, help="统计最近多少天")
    parser.add_argument("--project-id", type=int, default=None)
    args = parser.parse_args()
    path = generate(days=args.days, project_id=args.project_id)
    print(f"报表已生成：{path}")
    print(f"（存储目录：{settings.storage_dir}，报告目录：{REPORT_DIR}）")


if __name__ == "__main__":
    main()
