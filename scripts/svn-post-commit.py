#!/usr/bin/env python3
"""SVN post-commit hook helper for TraceHub.

Install this file as `<repository>/hooks/post-commit` or call it from an existing hook:

    #!/usr/bin/env python3
    import runpy
    import sys
    sys.argv = ["tracehub-svn-hook", sys.argv[1], sys.argv[2]]
    runpy.run_path("/opt/tracehub/scripts/svn-post-commit.py", run_name="__main__")

Required environment variables:
    TRACEHUB_URL             e.g. http://127.0.0.1:18080
    TRACEHUB_TOKEN           same value as backend INGEST_TOKEN
    TRACEHUB_REPOSITORY_KEY  repository_key configured in TraceHub

The hook never blocks a commit: it always exits 0. When the upload fails the
reason is reported back to TraceHub (best effort) so the 同步状态 page can show
why a repository stopped receiving revisions.
"""

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

SVNLOOK = os.getenv("TRACEHUB_SVNLOOK", "svnlook")
REQUEST_TIMEOUT = float(os.getenv("TRACEHUB_TIMEOUT_SECONDS", "3"))
COLLECT_DIFF = os.getenv("TRACEHUB_COLLECT_DIFF", "1") != "0"

# 后端 SvnRevisionIn 的上限：超了会被 422 拒收，钩子这边先截断，宁可少一把也不要整条丢。
MAX_MESSAGE = 8000
MAX_PATHS = 1000
MAX_PATH_LENGTH = 1000

REVISIONS_PATH = "/api/v1/integrations/svn/revisions"
FAILURES_PATH = "/api/v1/integrations/svn/sync-failures"

# svnlook diff 的文件段头：段头下面紧跟一行全是 "=" 的分隔线。
SECTION_PREFIXES = ("Added: ", "Modified: ", "Deleted: ", "Copied: ", "Index: ")
PROPERTY_HEADER = "Property changes on: "
SEPARATOR = "==="
# svn 1.8+ 用 "(Binary files differ)"，更老的版本用 "Cannot display: ..."。
BINARY_MARKERS = (
    "(Binary files differ)",
    "Cannot display: file marked as a binary type",
)


def svnlook(repository: str, revision: str, *args: str) -> str:
    result = subprocess.run(
        [SVNLOOK, *args, "-r", revision, repository],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


def parse_date(value: str) -> str:
    """Turn ``2026-10-22 10:15:01 +0800 (...)`` into ISO 8601."""
    match = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4})", value.strip())
    if not match:
        return datetime.now().astimezone().isoformat()
    return datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S %z").isoformat()


def _normalize_path(path: str) -> str:
    path = path.strip()
    return path if path.startswith("/") else f"/{path}"


def parse_changed_paths(value: str) -> list[dict]:
    """Parse ``svnlook changed`` output (``A   trunk/x`` style)."""
    paths = []
    for line in value.splitlines():
        if len(line) < 5:
            continue
        action = line[:4].strip() or "M"
        path = _normalize_path(line[4:])
        if not path or path == "/":
            continue
        if len(path) > MAX_PATH_LENGTH:
            continue
        paths.append(
            {
                "action": action[0],
                "path": path,
                "added_lines": None,
                "deleted_lines": None,
                "binary": False,
            }
        )
    return paths


def _section_path(line: str) -> str:
    """``Copied: trunk/e.txt (from rev 4, trunk/a.txt)`` -> ``trunk/e.txt``."""
    rest = line.split(": ", 1)[1].strip()
    if " (from " in rest:
        rest = rest.split(" (from ", 1)[0].strip()
    return rest


def diff_stats(diff: str) -> dict[str, dict]:
    """Extract per-file added/deleted line counts from ``svnlook diff`` output.

    Real output uses ``Added:/Modified:/Deleted:/Copied:`` section headers (not
    ``Index:``) and renders binary content as ``(Binary files differ)``. The diff
    also contains a ``Property changes on:`` block whose ``Added: svn:xxx`` lines
    must not be mistaken for file headers, and whose ``+``/``-`` lines must not be
    counted as code. A real file section header is only recognised when a
    ``====`` separator follows it, which cleanly excludes property lines.
    """
    result: dict[str, dict] = {}
    content_seen: set[str] = set()
    current: str | None = None
    in_property = False
    lines = diff.splitlines()
    total = len(lines)
    index = 0

    while index < total:
        line = lines[index]
        next_line = lines[index + 1] if index + 1 < total else ""

        if line.startswith(PROPERTY_HEADER):
            path = _normalize_path(_section_path(line))
            entry = result.setdefault(path, _empty_entry())
            # 纯属性变更不增删代码行；有内容段时以内容段为准。
            if path not in content_seen and entry["added_lines"] is None:
                entry["added_lines"] = 0
                entry["deleted_lines"] = 0
            in_property = True
            current = None
            index += 1
            continue

        if line.startswith(SECTION_PREFIXES) and next_line.startswith(SEPARATOR):
            path = _normalize_path(_section_path(line))
            result.setdefault(path, _empty_entry())
            content_seen.add(path)
            current = path
            in_property = False
            index += 2  # 跳过文件头和分隔线
            continue

        if in_property or current is None:
            index += 1
            continue

        entry = result[current]
        if any(marker in line for marker in BINARY_MARKERS):
            entry["binary"] = True
        elif line.startswith("+++") or line.startswith("---"):
            pass  # 差异的两个文件头，不算代码行
        elif line.startswith("+"):
            entry["added_lines"] = (entry["added_lines"] or 0) + 1
        elif line.startswith("-"):
            entry["deleted_lines"] = (entry["deleted_lines"] or 0) + 1
        index += 1

    # 有内容段的非二进制文件，没出现的 ± 就是 0（差异把该文件的增删行全打印了），
    # 否则一次纯新增的提交会被误判成"行数未完整统计"。
    for path in content_seen:
        entry = result[path]
        if entry["binary"]:
            continue
        if entry["added_lines"] is None:
            entry["added_lines"] = 0
        if entry["deleted_lines"] is None:
            entry["deleted_lines"] = 0

    return result


def _empty_entry() -> dict:
    return {"added_lines": None, "deleted_lines": None, "binary": False}


def collect_diff_stats(repository: str, revision: str, paths: list[dict]) -> None:
    """Best-effort line statistics; large or unreadable diffs stay incomplete.

    Only updates paths already reported by ``svnlook changed`` so the changed
    file count stays authoritative even if the diff mentions something else.
    """
    try:
        diff = svnlook(repository, revision, "diff")
    except (OSError, subprocess.SubprocessError):
        return

    stats = diff_stats(diff)
    for entry in paths:
        info = stats.get(_normalize_path(entry["path"]))
        if info is None:
            continue
        entry["binary"] = info["binary"]
        if info["binary"]:
            entry["added_lines"] = None
            entry["deleted_lines"] = None
        else:
            entry["added_lines"] = info["added_lines"]
            entry["deleted_lines"] = info["deleted_lines"]


def build_payload(repository: str, revision: str) -> dict:
    repository_key = os.environ["TRACEHUB_REPOSITORY_KEY"].strip()
    author = svnlook(repository, revision, "author").strip()[:128] or "unknown"
    message = svnlook(repository, revision, "log").strip()[:MAX_MESSAGE]
    committed_at = parse_date(svnlook(repository, revision, "date"))
    paths = parse_changed_paths(svnlook(repository, revision, "changed"))[:MAX_PATHS]
    if COLLECT_DIFF:
        collect_diff_stats(repository, revision, paths)

    return {
        "repository_key": repository_key,
        "revision": int(revision),
        "author": author,
        "committed_at": committed_at,
        "message": message,
        "paths": paths,
        "stats_complete": bool(paths)
        and all(
            path["binary"] or (path["added_lines"] is not None and path["deleted_lines"] is not None)
            for path in paths
        ),
    }


def _post_json(path: str, payload: dict) -> None:
    base_url = os.environ["TRACEHUB_URL"].rstrip("/")
    token = os.environ["TRACEHUB_TOKEN"]
    request = urllib.request.Request(
        f"{base_url}{path}",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-TraceHub-Token": token,
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
        response.read()


def report_failure(revision: str, exc: Exception) -> None:
    """Best-effort failure report; never raises so the hook still exits cleanly."""
    repository_key = os.getenv("TRACEHUB_REPOSITORY_KEY", "").strip()
    if not repository_key:
        return
    message = f"r{revision} 上报失败：{exc}"[:1000]
    try:
        _post_json(FAILURES_PATH, {"repository_key": repository_key, "message": message})
    except (OSError, ValueError, KeyError, urllib.error.URLError) as report_exc:
        print(f"TraceHub SVN hook could not report failure: {report_exc}", file=sys.stderr)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: svn-post-commit.py <repository-path> <revision>", file=sys.stderr)
        return 0

    repository, revision = sys.argv[1], sys.argv[2]
    try:
        _post_json(REVISIONS_PATH, build_payload(repository, revision))
    except (KeyError, OSError, ValueError, subprocess.SubprocessError, urllib.error.URLError) as exc:
        # post-commit 不能拒绝一次已经完成的提交，只回执给 TraceHub 并退出 0。
        report_failure(revision, exc)
        print(f"TraceHub SVN hook failed for r{revision}: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
