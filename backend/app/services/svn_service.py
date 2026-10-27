"""通过官方 SVN 客户端手动读取仓库 revision。"""

import logging
import subprocess
import xml.etree.ElementTree as ET
from datetime import datetime

from pydantic import ValidationError

from app.core.config import settings
from app.schemas.code_repository import SvnPathData, SvnRevisionData

logger = logging.getLogger(__name__)

SECTION_PREFIXES = ("Added: ", "Modified: ", "Deleted: ", "Copied: ", "Index: ")
PROPERTY_HEADER = "Property changes on: "
BINARY_MARKERS = (
    "(Binary files differ)",
    "Cannot display: file marked as a binary type",
)


class SvnSyncError(RuntimeError):
    """可直接展示给使用者的 SVN 读取失败。"""


def fetch_head_revision(url: str, *, username: str | None, password: str | None) -> int:
    """读取仓库当前 HEAD revision。"""
    output = _run_svn(["info", "--show-item", "revision", url], username=username, password=password)
    try:
        return int(output.strip())
    except ValueError as exc:
        raise SvnSyncError("SVN 返回的 HEAD revision 无法识别") from exc


def fetch_revisions(
    url: str,
    *,
    start_revision: int,
    end_revision: int,
    username: str | None,
    password: str | None,
) -> list[SvnRevisionData]:
    """读取指定 revision 区间的提交元数据，并尽力统计增删行数。"""
    output = _run_svn(
        [
            "log",
            "--xml",
            "--verbose",
            "-r",
            f"{start_revision}:{end_revision}",
            url,
        ],
        username=username,
        password=password,
    )
    revisions = _parse_log(output)
    if settings.svn_collect_diff:
        for revision in revisions:
            _attach_diff_stats(url, revision, username=username, password=password)
    return revisions


def fetch_revision_diff(
    url: str,
    revision: int,
    *,
    username: str | None,
    password: str | None,
) -> tuple[str, bool]:
    """按需读取单次提交的 diff，并限制返回给页面的内容大小。"""
    output = _run_svn(
        ["diff", "-c", str(revision), "--internal-diff", url],
        username=username,
        password=password,
    )
    return _limit_diff(output)


def parse_diff_stats(diff: str) -> dict[str, dict]:
    """从 `svn diff` 输出提取逐文件增删行数与二进制标记。"""
    result: dict[str, dict] = {}
    content_seen: set[str] = set()
    current: str | None = None
    in_property = False
    lines = diff.splitlines()
    index = 0

    while index < len(lines):
        line = lines[index]
        next_line = lines[index + 1] if index + 1 < len(lines) else ""

        if line.startswith(PROPERTY_HEADER):
            path = _normalize_path(_section_path(line))
            entry = result.setdefault(path, _empty_entry())
            if path not in content_seen and entry["added_lines"] is None:
                entry["added_lines"] = 0
                entry["deleted_lines"] = 0
            in_property = True
            current = None
            index += 1
            continue

        if line.startswith(SECTION_PREFIXES) and next_line.startswith("==="):
            path = _normalize_path(_section_path(line))
            result.setdefault(path, _empty_entry())
            content_seen.add(path)
            current = path
            in_property = False
            index += 2
            continue

        if in_property or current is None:
            index += 1
            continue

        entry = result[current]
        if any(marker in line for marker in BINARY_MARKERS):
            entry["binary"] = True
        elif line.startswith(("+++", "---")):
            pass
        elif line.startswith("+"):
            entry["added_lines"] = (entry["added_lines"] or 0) + 1
        elif line.startswith("-"):
            entry["deleted_lines"] = (entry["deleted_lines"] or 0) + 1
        index += 1

    for path in content_seen:
        entry = result[path]
        if entry["binary"]:
            continue
        entry["added_lines"] = entry["added_lines"] or 0
        entry["deleted_lines"] = entry["deleted_lines"] or 0
    return result


def _limit_diff(diff: str) -> tuple[str, bool]:
    max_lines = max(settings.svn_diff_view_max_lines, 1)
    max_chars = max(settings.svn_diff_view_max_chars, 1)
    lines = diff.splitlines()
    truncated = len(lines) > max_lines
    content = "\n".join(lines[:max_lines])
    if len(content) > max_chars:
        content = content[:max_chars]
        truncated = True
    return content, truncated


def _run_svn(args: list[str], *, username: str | None, password: str | None) -> str:
    command = [settings.svn_binary, *args, "--non-interactive", "--no-auth-cache"]
    if username:
        command.extend(["--username", username])
    stdin = None
    if password:
        command.append("--password-from-stdin")
        stdin = f"{password}\n"

    try:
        completed = subprocess.run(
            command,
            input=stdin,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=settings.svn_timeout_seconds,
            check=False,
        )
    except FileNotFoundError as exc:
        raise SvnSyncError("后端服务器未安装 SVN 客户端，请安装 subversion 后重试") from exc
    except subprocess.TimeoutExpired as exc:
        raise SvnSyncError(f"SVN 操作超时（{settings.svn_timeout_seconds:g} 秒）") from exc

    if completed.returncode != 0:
        raise SvnSyncError(_readable_command_error(completed.stderr))
    return completed.stdout


def _parse_log(output: str) -> list[SvnRevisionData]:
    try:
        root = ET.fromstring(output)
    except ET.ParseError as exc:
        raise SvnSyncError("SVN 返回的提交日志格式无法解析") from exc

    revisions: list[SvnRevisionData] = []
    for entry in root.findall("logentry"):
        revision_text = entry.attrib.get("revision", "")
        try:
            revision = int(revision_text)
        except ValueError:
            continue

        paths: list[SvnPathData] = []
        for path_node in entry.findall("./paths/path"):
            if path_node.attrib.get("kind") == "dir":
                continue
            path = _normalize_path(path_node.text or "")
            if not path or len(path) > 1000:
                continue
            paths.append(
                SvnPathData(
                    action=(path_node.attrib.get("action") or "M")[:8],
                    path=path,
                    added_lines=None,
                    deleted_lines=None,
                    binary=False,
                )
            )

        date_text = entry.findtext("date") or ""
        try:
            committed_at = datetime.fromisoformat(date_text.replace("Z", "+00:00"))
        except ValueError:
            committed_at = datetime.now().astimezone()

        try:
            revisions.append(
                SvnRevisionData(
                    revision=revision,
                    author=(entry.findtext("author") or "unknown").strip()[:128] or "unknown",
                    committed_at=committed_at,
                    message=(entry.findtext("msg") or "").strip()[:8000],
                    paths=paths,
                    stats_complete=False,
                )
            )
        except ValidationError as exc:
            raise SvnSyncError(f"SVN r{revision} 的提交元数据格式无法解析") from exc
    return revisions


def _attach_diff_stats(
    url: str,
    revision: SvnRevisionData,
    *,
    username: str | None,
    password: str | None,
) -> None:
    if not revision.paths:
        return
    if settings.svn_diff_max_paths > 0 and len(revision.paths) > settings.svn_diff_max_paths:
        logger.info(
            "SVN r%s 有 %s 条变更路径，超过行数统计上限 %s，跳过 diff",
            revision.revision,
            len(revision.paths),
            settings.svn_diff_max_paths,
        )
        return
    try:
        diff = _run_svn(
            ["diff", "-c", str(revision.revision), "--internal-diff", url],
            username=username,
            password=password,
        )
    except SvnSyncError as exc:
        logger.warning("SVN r%s 行数统计失败：%s", revision.revision, exc)
        return

    stats = parse_diff_stats(diff)
    for path in revision.paths:
        info = stats.get(path.path)
        if info is None:
            continue
        path.binary = info["binary"]
        if path.binary:
            path.added_lines = None
            path.deleted_lines = None
        else:
            path.added_lines = info["added_lines"]
            path.deleted_lines = info["deleted_lines"]

    revision.stats_complete = all(
        path.binary or (path.added_lines is not None and path.deleted_lines is not None)
        for path in revision.paths
    )


def _readable_command_error(stderr: str) -> str:
    message = stderr.strip()
    if "E170001" in message:
        return "SVN 认证失败，请检查仓库账号和密码"
    if any(code in message for code in ("E170013", "E670002", "E000111")):
        return "无法连接 SVN 服务器，请检查地址、网络和证书"
    if "E215004" in message:
        return "SVN 服务器要求提供账号密码"
    if "E170000" in message:
        return "SVN 地址不可访问，请检查仓库地址"

    last_line = next((line.strip() for line in reversed(message.splitlines()) if line.strip()), "")
    return f"SVN 命令执行失败：{last_line[:300]}" if last_line else "SVN 命令执行失败"


def _section_path(line: str) -> str:
    rest = line.split(": ", 1)[1].strip()
    if " (from " in rest:
        rest = rest.split(" (from ", 1)[0].strip()
    return rest


def _normalize_path(path: str) -> str:
    value = path.strip()
    if not value:
        return ""
    return value if value.startswith("/") else f"/{value}"


def _empty_entry() -> dict:
    return {"added_lines": None, "deleted_lines": None, "binary": False}
