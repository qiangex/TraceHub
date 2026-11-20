"""把 Markdown 里的本地图片内嵌成 data URI 的命令行入口。

资料导入只认内嵌（`data:`）图片：Markdown 里写本地绝对路径，浏览器上传时
读不到，图片就会丢。上传前先用这个命令转一遍，图片就跟着文档走了。

    cd backend
    uv run python -m app.embed_images 原稿.md                 # 生成 原稿.内嵌.md
    uv run python -m app.embed_images 原稿.md -o 内嵌.md      # 指定输出
    uv run python -m app.embed_images 原稿.md --in-place      # 就地覆盖
    uv run python -m app.embed_images 原稿.md --dry-run       # 只看统计，不写文件

转换只改图片引用，其余正文一字不动；相对路径按输入文件所在目录解析。
"""

import argparse
from pathlib import Path

from app.services.library.parsing.embed import embed_local_images

DEFAULT_SUFFIX = ".内嵌"


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="python -m app.embed_images",
        description="把 Markdown 的本地图片内嵌为 data URI",
    )
    parser.add_argument("source", type=Path, help="待转换的 Markdown 文件")
    parser.add_argument("-o", "--output", type=Path, default=None, help="输出文件，默认写在源文件旁")
    parser.add_argument("--in-place", action="store_true", help="直接覆盖源文件")
    parser.add_argument("--dry-run", action="store_true", help="只统计，不写文件")
    return parser


def _default_output(source: Path) -> Path:
    """生成默认输出路径：源文件旁加「.内嵌」后缀。"""
    return source.with_name(f"{source.stem}{DEFAULT_SUFFIX}{source.suffix}")


def main(argv: list[str] | None = None) -> int:
    """命令行入口。"""
    args = build_parser().parse_args(argv)
    source: Path = args.source
    if not source.is_file():
        print(f"找不到文件：{source}")
        return 1
    if args.in_place and args.output is not None:
        print("--in-place 与 -o 不能同时使用")
        return 2

    result = embed_local_images(source.read_text(encoding="utf-8"), base_dir=source.parent)
    print(f"内嵌成功 {result.embedded} 张，跳过 {result.skipped} 张（外链或已内嵌）")
    if result.missing:
        print(f"找不到 {len(result.missing)} 张本地图片，原样保留：")
        for path in result.missing:
            print(f"  - {path}")
    if result.unsupported:
        print(f"{len(result.unsupported)} 个本地路径不是图片，未处理：")
        for path in result.unsupported:
            print(f"  - {path}")

    if args.dry_run:
        print("dry-run：未写入文件")
        return 0

    target = source if args.in_place else (args.output or _default_output(source))
    target.write_text(result.text, encoding="utf-8")
    print(f"已写入 {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
