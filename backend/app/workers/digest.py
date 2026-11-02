"""生成周期报表并落盘，供人工确认后发出。

用法：
    .venv/bin/python -m app.workers.digest --days 7
    .venv/bin/python -m app.workers.digest --days 7 --project-id 1
    .venv/bin/python -m app.workers.digest --days 7 --push
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from app.core.config import settings
from app.db.session import SessionLocal
from app.services import digest_delivery
from app.services.ai import weekly_report

REPORT_DIR = Path("data/reports")


def generate(
    days: int | None = None,
    project_id: int | None = None,
    *,
    push: bool = False,
    output_format: str | None = None,
) -> Path:
    days = days or settings.digest_default_days
    with SessionLocal() as db:
        report = weekly_report(db, days=days, project_id=project_id)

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

    if push:
        delivered, error = digest_delivery.deliver(report, markdown.read_text(encoding="utf-8"), output_format)
        if not delivered:
            raise RuntimeError(f"摘要推送失败：{error}")
    return markdown


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 TraceHub 周期报表")
    parser.add_argument("--days", type=int, default=None, help="统计最近多少天，默认读 DIGEST_DEFAULT_DAYS")
    parser.add_argument("--project-id", type=int, default=None)
    parser.add_argument("--push", action="store_true", help="生成后推送到 DIGEST_WEBHOOK_URL")
    parser.add_argument(
        "--push-format",
        choices=sorted(digest_delivery.SUPPORTED_FORMATS),
        default=None,
        help="推送格式，默认读 DIGEST_WEBHOOK_FORMAT",
    )
    args = parser.parse_args()

    try:
        path = generate(
            days=args.days,
            project_id=args.project_id,
            push=args.push,
            output_format=args.push_format,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from exc
    print(f"报表已生成：{path}")
    print(f"（存储目录：{settings.storage_dir}，报告目录：{REPORT_DIR}）")


if __name__ == "__main__":
    main()
