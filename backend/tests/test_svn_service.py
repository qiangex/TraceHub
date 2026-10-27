"""SVN 手动拉取客户端解析与命令调用。"""

from types import SimpleNamespace

from app.core.config import settings
from app.services import svn_service

SEP = "=" * 67

LOG_XML = """<?xml version="1.0" encoding="UTF-8"?>
<log>
<logentry revision="3">
<author>zhangsan</author>
<date>2026-10-27T04:39:33.058944Z</date>
<paths>
<path kind="dir" action="M" text-mods="true">/trunk/src</path>
<path kind="file" action="M" text-mods="true">/trunk/src/a.txt</path>
</paths>
<msg>fix: 关联 TH-7</msg>
</logentry>
</log>
"""

DIFF_OUTPUT = "\n".join(
    [
        "Index: trunk/src/a.txt",
        SEP,
        "--- trunk/src/a.txt\t(revision 2)",
        "+++ trunk/src/a.txt\t(revision 3)",
        "@@ -1 +1,2 @@",
        " one",
        "+two",
        "",
        "Added: trunk/bin.dat",
        SEP,
        "(Binary files differ)",
        "",
        "Property changes on: trunk/src/a.txt",
        "_" * 67,
        "Added: svn:keywords",
        "## -0,0 +1 ##",
        "+Id",
        "",
    ]
)


def test_fetch_revisions_parses_log_without_diff(monkeypatch):
    monkeypatch.setattr(settings, "svn_collect_diff", False)
    monkeypatch.setattr(
        svn_service,
        "_run_svn",
        lambda args, *, username, password: LOG_XML,
    )

    revisions = svn_service.fetch_revisions(
        "svn://svn.example.com/project",
        start_revision=3,
        end_revision=3,
        username="svn-service",
        password="secret",
    )

    assert len(revisions) == 1
    revision = revisions[0]
    assert revision.revision == 3
    assert revision.author == "zhangsan"
    assert revision.message == "fix: 关联 TH-7"
    assert [(path.action, path.path) for path in revision.paths] == [("M", "/trunk/src/a.txt")]
    assert revision.stats_complete is False


def test_parse_log_allows_large_revision_path_count():
    path_nodes = "\n".join(
        f'<path kind="file" action="A">/trunk/generated/file-{index}.ts</path>'
        for index in range(2688)
    )
    output = f"""<?xml version="1.0" encoding="UTF-8"?>
<log>
<logentry revision="9">
<author>zhangsan</author>
<date>2026-10-27T04:39:33.058944Z</date>
<paths>
{path_nodes}
</paths>
<msg>chore: bulk import</msg>
</logentry>
</log>
"""

    revisions = svn_service._parse_log(output)

    assert len(revisions) == 1
    assert len(revisions[0].paths) == 2688


def test_attach_diff_stats_skips_revision_over_path_limit(monkeypatch):
    monkeypatch.setattr(settings, "svn_diff_max_paths", 1000)
    monkeypatch.setattr(
        svn_service,
        "_run_svn",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("不应执行 svn diff")),
    )
    revision = svn_service.SvnRevisionData(
        revision=9,
        author="zhangsan",
        committed_at="2026-10-27T04:39:33Z",
        message="chore: bulk import",
        paths=[
            svn_service.SvnPathData(action="A", path=f"/trunk/generated/file-{index}.ts")
            for index in range(1001)
        ],
        stats_complete=False,
    )

    svn_service._attach_diff_stats(
        "svn://svn.example.com/project",
        revision,
        username=None,
        password=None,
    )

    assert revision.stats_complete is False


def test_parse_diff_stats_counts_lines_binary_and_property_changes():
    stats = svn_service.parse_diff_stats(DIFF_OUTPUT)

    assert stats["/trunk/src/a.txt"] == {
        "added_lines": 1,
        "deleted_lines": 0,
        "binary": False,
    }
    assert stats["/trunk/bin.dat"] == {
        "added_lines": None,
        "deleted_lines": None,
        "binary": True,
    }


def test_fetch_revision_diff_limits_large_output(monkeypatch):
    monkeypatch.setattr(settings, "svn_diff_view_max_lines", 3)
    monkeypatch.setattr(settings, "svn_diff_view_max_chars", 1000)
    monkeypatch.setattr(
        svn_service,
        "_run_svn",
        lambda args, *, username, password: "line 1\nline 2\nline 3\nline 4",
    )

    diff, truncated = svn_service.fetch_revision_diff(
        "svn://svn.example.com/project",
        revision=9,
        username="svn-service",
        password="secret",
    )

    assert diff == "line 1\nline 2\nline 3"
    assert truncated is True


def test_run_svn_passes_password_on_stdin_not_argv(monkeypatch):
    captured: dict = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(svn_service.subprocess, "run", fake_run)
    output = svn_service._run_svn(
        ["info", "--show-item", "revision", "svn://svn.example.com/project"],
        username="svn-service",
        password="secret",
    )

    assert output == "ok"
    assert "--password-from-stdin" in captured["command"]
    assert "secret" not in captured["command"]
    assert captured["kwargs"]["input"] == "secret\n"
    assert captured["kwargs"]["encoding"] == "utf-8"
    assert captured["kwargs"]["errors"] == "replace"


def test_run_svn_maps_auth_error(monkeypatch):
    monkeypatch.setattr(
        svn_service.subprocess,
        "run",
        lambda *args, **kwargs: SimpleNamespace(
            returncode=1,
            stdout="",
            stderr="svn: E170001: Authentication required",
        ),
    )

    try:
        svn_service._run_svn(["info", "svn://svn.example.com/project"], username=None, password=None)
    except svn_service.SvnSyncError as exc:
        assert str(exc) == "SVN 认证失败，请检查仓库账号和密码"
    else:
        raise AssertionError("认证失败应抛出 SvnSyncError")
