"""SVN post-commit 钩子的解析逻辑（用真实 svnlook 输出做样本）。"""

import importlib.util
from pathlib import Path

import pytest

HOOK_PATH = Path(__file__).resolve().parents[2] / "scripts" / "svn-post-commit.py"

SEP = "=" * 67

MODIFIED_AND_ADDED = "\n".join(
    [
        "Modified: trunk/a.txt",
        SEP,
        "--- trunk/a.txt\t2026-10-26 06:18:37 UTC (rev 2)",
        "+++ trunk/a.txt\t2026-10-26 06:18:38 UTC (rev 3)",
        "@@ -1 +1,2 @@",
        " line1",
        "+line2",
        "",
        "Added: trunk/b.txt",
        SEP,
        "--- trunk/b.txt\t                        (rev 0)",
        "+++ trunk/b.txt\t2026-10-26 06:18:38 UTC (rev 3)",
        "@@ -0,0 +1 @@",
        "+new",
        "",
    ]
)

ADDED_AND_COPIED = "\n".join(
    [
        "Added: trunk/d.txt",
        SEP,
        "--- trunk/d.txt\t                        (rev 0)",
        "+++ trunk/d.txt\t2026-10-26 06:19:31 UTC (rev 6)",
        "@@ -0,0 +1 @@",
        "+x",
        "",
        "Copied: trunk/e.txt (from rev 4, trunk/a.txt)",
        SEP,
        "--- trunk/e.txt\t                        (rev 0)",
        "+++ trunk/e.txt\t2026-10-26 06:19:31 UTC (rev 6)",
        "@@ -0,0 +1,3 @@",
        "+line1",
        "+line2",
        "+line3",
        "",
    ]
)

BINARY_WITH_PROPERTY = "\n".join(
    [
        "Added: trunk/bin.dat",
        SEP,
        "(Binary files differ)",
        "",
        "Index: trunk/bin.dat",
        SEP,
        "--- trunk/bin.dat\t2026-10-26 06:19:31 UTC (rev 6)",
        "+++ trunk/bin.dat\t2026-10-26 06:21:18 UTC (rev 7)",
        "",
        "Property changes on: trunk/bin.dat",
        "_" * 67,
        "Added: svn:mime-type",
        "## -0,0 +1 ##",
        "+application/octet-stream",
        "\\ No newline at end of property",
        "",
    ]
)

PROPERTY_ONLY = "\n".join(
    [
        "Property changes on: trunk/x.txt",
        "_" * 67,
        "Modified: svn:keywords",
        "## -0,0 +1 ##",
        "+Id",
        "\\ No newline at end of property",
        "",
    ]
)


@pytest.fixture(scope="module")
def hook():
    spec = importlib.util.spec_from_file_location("tracehub_svn_hook", HOOK_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_parse_changed_paths_normalizes_and_strips_action(hook):
    paths = hook.parse_changed_paths("A   trunk/b.txt\nU   trunk/a.txt\n")
    assert [(path["action"], path["path"]) for path in paths] == [
        ("A", "/trunk/b.txt"),
        ("U", "/trunk/a.txt"),
    ]


def test_diff_stats_counts_real_section_headers(hook):
    stats = hook.diff_stats(MODIFIED_AND_ADDED)
    assert stats["/trunk/a.txt"] == {"added_lines": 1, "deleted_lines": 0, "binary": False}
    assert stats["/trunk/b.txt"] == {"added_lines": 1, "deleted_lines": 0, "binary": False}


def test_diff_stats_handles_copied_header_with_from_suffix(hook):
    stats = hook.diff_stats(ADDED_AND_COPIED)
    assert stats["/trunk/d.txt"]["added_lines"] == 1
    assert stats["/trunk/e.txt"]["added_lines"] == 3
    assert not any("from rev" in key for key in stats)


def test_diff_stats_flags_binary_and_ignores_property_lines(hook):
    stats = hook.diff_stats(BINARY_WITH_PROPERTY)
    assert stats["/trunk/bin.dat"]["binary"] is True
    # 二进制文件不计行数；属性块的 "+" 行也不能算进代码行
    assert stats["/trunk/bin.dat"]["added_lines"] is None
    # 属性块里的 "Added: svn:mime-type" 不能被当成文件头
    assert "/svn:mime-type" not in stats


def test_diff_stats_treats_property_only_change_as_zero_lines(hook):
    stats = hook.diff_stats(PROPERTY_ONLY)
    assert stats["/trunk/x.txt"] == {"added_lines": 0, "deleted_lines": 0, "binary": False}
    assert "/svn:keywords" not in stats


def test_collect_diff_stats_only_updates_reported_paths(hook, monkeypatch):
    monkeypatch.setattr(hook, "svnlook", lambda *args: MODIFIED_AND_ADDED)
    paths = [{"action": "A", "path": "/trunk/a.txt", "added_lines": None, "deleted_lines": None, "binary": False}]
    hook.collect_diff_stats("/repo", "3", paths)
    assert paths == [
        {"action": "A", "path": "/trunk/a.txt", "added_lines": 1, "deleted_lines": 0, "binary": False}
    ]

    empty: list[dict] = []
    hook.collect_diff_stats("/repo", "3", empty)
    assert empty == []


def test_build_payload_marks_binary_commit_complete(hook, monkeypatch):
    monkeypatch.setenv("TRACEHUB_REPOSITORY_KEY", "customer-platform")
    monkeypatch.setattr(hook, "COLLECT_DIFF", True)

    def fake_svnlook(repository, revision, *args):
        return {
            "author": "aq\n",
            "log": "add binary TH-9\n",
            "date": "2026-10-26 14:21:18 +0800 (Mon, 26 Oct 2026)\n",
            "changed": "A   trunk/bin.dat\n",
            "diff": BINARY_WITH_PROPERTY,
        }[args[0]]

    monkeypatch.setattr(hook, "svnlook", fake_svnlook)

    payload = hook.build_payload("/repo", "7")
    assert payload["revision"] == 7
    assert payload["author"] == "aq"
    assert payload["message"] == "add binary TH-9"
    assert payload["paths"][0]["path"] == "/trunk/bin.dat"
    assert payload["paths"][0]["binary"] is True
    assert payload["stats_complete"] is True


def test_main_exits_zero_and_reports_failure(hook, monkeypatch):
    monkeypatch.setattr(hook.sys, "argv", ["svn-post-commit.py", "/repo", "3"])

    def boom(*args):
        raise ValueError("boom")

    reported: list[tuple[str, str]] = []
    monkeypatch.setattr(hook, "build_payload", boom)
    monkeypatch.setattr(hook, "report_failure", lambda revision, exc: reported.append((revision, str(exc))))

    assert hook.main() == 0
    assert reported == [("3", "boom")]
