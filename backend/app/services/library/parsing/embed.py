"""把 Markdown 里的本地图片内嵌成 data URI，让图片跟着文档一起导入。

资料导入只认内嵌（`data:`）图片：浏览器上传时读不到 Markdown 里写的本地
绝对路径，那些图片就会丢。这个模块在导入前把本地图片读出来、Base64 内嵌进
文件，图片不再依赖本机磁盘。

识别规则直接复用 `md.py` 里解析器用的正则，保证“能内嵌的”和“能解析的”是
同一套口径：解析器认不出的写法，这里也不会自作主张地改。
"""

import base64
import mimetypes
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote

from app.services.library.parsing.md import (
    HTML_IMG_SRC_RE,
    IMAGE_HTML_RE,
    IMAGE_MD_RE,
)

NON_LOCAL_PREFIXES = ("data:", "http://", "https://", "//")
FALLBACK_CONTENT_TYPE = "application/octet-stream"


@dataclass
class EmbedResult:
    """一次内嵌转换的结果。

    `text` 是转换后的正文；其余字段用来向用户交代做了什么、哪些没做成。
    `skipped` 含已经是 data URI 或远程链接的引用，`missing` 是找不到的本地
    文件，`unsupported` 是存在但不是图片类型的本地文件。
    """

    text: str
    embedded: int = 0
    skipped: int = 0
    missing: list[str] = field(default_factory=list)
    unsupported: list[str] = field(default_factory=list)

    @property
    def changed(self) -> bool:
        """是否实际改动了正文。"""
        return self.embedded > 0


def _data_uri(src: str, base_dir: Path) -> tuple[str | None, str, str]:
    """把单个图片引用转成 data URI。

    返回 `(data_uri, 状态, 说明)`；状态为 embedded / skipped / missing /
    unsupported，`data_uri` 只有 embedded 时才非空。
    """
    raw = src.strip()
    if not raw or raw.lower().startswith(NON_LOCAL_PREFIXES):
        return None, "skipped", raw

    candidate = raw[7:] if raw.lower().startswith("file://") else raw
    path = Path(unquote(candidate))
    if not path.is_absolute():
        path = base_dir / path

    if not path.is_file():
        return None, "missing", raw

    content_type = mimetypes.guess_type(path.name)[0] or FALLBACK_CONTENT_TYPE
    if not content_type.startswith("image/"):
        return None, "unsupported", raw

    payload = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{content_type};base64,{payload}", "embedded", raw


def embed_local_images(text: str, base_dir: Path | str = ".") -> EmbedResult:
    """把正文里指向本地文件的图片内嵌为 data URI。

    只处理 Markdown 的 `![](...)` 和 HTML 的 `<img src="...">`，两种写法都
    保留 `alt` 和其余属性（例如 Typora 的 `style="zoom:30%;"`）。远程链接、
    已内嵌的图片和找不到的本地文件原样保留，只在结果里计数。
    """
    base = Path(base_dir)
    result = EmbedResult(text=text)

    def record(status: str, description: str) -> None:
        """按状态归类一次引用。"""
        if status == "embedded":
            result.embedded += 1
        elif status == "missing":
            result.missing.append(description)
        elif status == "unsupported":
            result.unsupported.append(description)
        else:
            result.skipped += 1

    def replace_markdown(match) -> str:
        """替换 Markdown 图片语法里的本地路径。"""
        alt, src = match.group(1), match.group(2)
        uri, status, description = _data_uri(src, base)
        record(status, description)
        return f"![{alt}]({uri})" if uri else match.group(0)

    def replace_html(match) -> str:
        """替换 HTML img 里的本地 src，保留标签其余属性。"""
        tag = match.group(0)
        src_match = HTML_IMG_SRC_RE.search(tag)
        if not src_match:
            return tag
        uri, status, description = _data_uri(src_match.group(1), base)
        record(status, description)
        if not uri:
            return tag
        return f"{tag[: src_match.start(1)]}{uri}{tag[src_match.end(1):]}"

    result.text = IMAGE_MD_RE.sub(replace_markdown, text)
    result.text = IMAGE_HTML_RE.sub(replace_html, result.text)
    return result


__all__ = ["EmbedResult", "embed_local_images"]
