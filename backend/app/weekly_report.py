"""周报草稿的命令行入口。

刻意不引入调度器和队列：需要"到点自动出周报"时，让系统 cron / CI / 容器定时调用这个模块，
把输出直接交给邮件或 IM 机器人即可。用法与 `python -m app.seed` 一致。

    python -m app.weekly_report                     # 近 7 天，打印 Markdown
    python -m app.weekly_report --days 30           # 近 30 天
    python -m app.weekly_report --project 2          # 只看某个项目
    python -m app.weekly_report --json               # 输出结构化结果，方便别的脚本消费
    python -m app.weekly_report --out report.md      # 落盘，不打印正文
"""

import argparse
import json
from pathlib import Path

from app.db.session import SessionLocal
from app.services.ai.reports import render_markdown, weekly_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.weekly_report", description="生成周报草稿")
    parser.add_argument("--days", type=int, default=7, help="统计最近多少天，默认 7")
    parser.add_argument("--project", type=int, default=None, help="只看某个项目 ID，默认全部")
    parser.add_argument("--json", action="store_true", help="输出 JSON，而不是 Markdown")
    parser.add_argument("--out", type=Path, default=None, help="写入文件，默认打印到标准输出")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    with SessionLocal() as db:
        report = weekly_report(db, days=args.days, project_id=args.project)

    output = json.dumps(report, ensure_ascii=False, indent=2) if args.json else render_markdown(report)
    if args.out:
        args.out.write_text(output if output.endswith("\n") else output + "\n", encoding="utf-8")
        print(f"已写入 {args.out}")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
