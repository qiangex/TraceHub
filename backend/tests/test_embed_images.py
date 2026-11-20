"""Markdown 本地图片内嵌命令：让图片跟着文档一起导入。"""

import base64

from app import embed_images as cli
from app.services.library.parsing.embed import embed_local_images
from app.services.library.parsing.md import count_image_refs, extract_inline_images

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Wl6sAAAAASUVORK5CYII="
)


def _write_png(path) -> None:
    """写一张最小的 PNG，用作待内嵌的本地图片。"""
    path.write_bytes(TINY_PNG)


def test_embed_reads_local_markdown_image(tmp_path):
    """Markdown 里指向本地文件的图片会被内嵌，解析器能读到。"""
    _write_png(tmp_path / "shot.png")
    text = "## 2026-04-03\n\n- [x] 归档界面调整\n\n![截图](shot.png)\n"

    result = embed_local_images(text, base_dir=tmp_path)

    assert result.embedded == 1
    assert not result.missing
    assert "data:image/png;base64," in result.text
    assert len(extract_inline_images(result.text)) == 1


def test_embed_resolves_absolute_path_and_keeps_html_style(tmp_path):
    """绝对路径能内嵌；HTML img 的其余属性（Typora 缩放）保留。"""
    image = tmp_path / "归档审核.jpg"
    image.write_bytes(b"\xff\xd8\xff" + b"0" * 32)
    text = f'<img src="{image}" alt="归档审核" style="zoom:30%;" />'

    result = embed_local_images(text, base_dir=tmp_path)

    assert result.embedded == 1
    assert "data:image/jpeg;base64," in result.text
    assert 'style="zoom:30%;"' in result.text
    assert count_image_refs(result.text) == 1


def test_embed_leaves_remote_and_missing_images_untouched(tmp_path):
    """远程链接、已内嵌图片和找不到的文件都原样保留，只做统计。"""
    remote = "![a](https://example.com/a.png)"
    data_uri = f"![b](data:image/png;base64,{base64.b64encode(TINY_PNG).decode()})"
    missing = "![c](nope.png)"
    text = f"{remote}\n{data_uri}\n{missing}\n"

    result = embed_local_images(text, base_dir=tmp_path)

    assert result.embedded == 0
    assert result.skipped == 2
    assert result.missing == ["nope.png"]
    assert remote in result.text
    assert missing in result.text


def test_cli_writes_embedded_copy(tmp_path, capsys):
    """命令默认在源文件旁生成带「.内嵌」后缀的副本。"""
    _write_png(tmp_path / "shot.png")
    source = tmp_path / "orig.md"
    source.write_text("![x](shot.png)\n", encoding="utf-8")

    assert cli.main([str(source)]) == 0

    target = tmp_path / "orig.内嵌.md"
    assert target.is_file()
    assert "data:image/png;base64," in target.read_text(encoding="utf-8")
    assert "data:image/png;base64," not in source.read_text(encoding="utf-8")
    assert f"已写入 {target}" in capsys.readouterr().out


def test_cli_in_place_overwrites_source(tmp_path):
    """--in-place 直接改写源文件。"""
    _write_png(tmp_path / "shot.png")
    source = tmp_path / "orig.md"
    source.write_text("![x](shot.png)\n", encoding="utf-8")

    assert cli.main([str(source), "--in-place"]) == 0

    assert "data:image/png;base64," in source.read_text(encoding="utf-8")


def test_cli_dry_run_does_not_write(tmp_path, capsys):
    """--dry-run 只统计不落盘。"""
    _write_png(tmp_path / "shot.png")
    source = tmp_path / "orig.md"
    source.write_text("![x](shot.png)\n", encoding="utf-8")

    assert cli.main([str(source), "--dry-run"]) == 0

    assert not (tmp_path / "orig.内嵌.md").exists()
    assert "dry-run" in capsys.readouterr().out
