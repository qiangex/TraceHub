"""周报草稿的命令行出口。"""

from datetime import date

from sqlalchemy.orm import sessionmaker

from app import weekly_report as cli
from app.models import Item
from app.models.enums import ItemStatus
from app.services import digest_delivery
from app.services.ai.reports import render_markdown


def _factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def test_render_markdown_lists_every_section():
    text = render_markdown(
        {
            "text": "近 7 天：新增 0 条。",
            "sections": {"新增": [], "已完成": ["[TH-1] 修好了"]},
        }
    )
    assert text.startswith("近 7 天：新增 0 条。")
    assert "## 新增\n- 无" in text
    assert "## 已完成\n- [TH-1] 修好了" in text


def test_cli_prints_markdown(engine, admin_user, monkeypatch, capsys):
    factory = _factory(engine)
    with factory() as db:
        db.add(
            Item(
                type="issue",
                title="命令行周报里的记录",
                status=ItemStatus.PENDING,
                reporter_id=admin_user.id,
                dept_id=admin_user.dept_id,
                due_date=date.today(),
            )
        )
        db.commit()

    monkeypatch.setattr(cli, "SessionLocal", factory)
    assert cli.main(["--days", "7"]) == 0

    output = capsys.readouterr().out
    assert "近 7 天" in output
    assert "命令行周报里的记录" in output


def test_cli_writes_file(tmp_path, engine, admin_user, monkeypatch, capsys):
    monkeypatch.setattr(cli, "SessionLocal", _factory(engine))
    target = tmp_path / "report.md"

    assert cli.main(["--days", "30", "--json", "--out", str(target)]) == 0

    assert f"已写入 {target}" in capsys.readouterr().out
    assert '"days": 30' in target.read_text(encoding="utf-8")


def test_cli_push_reports_delivery_failure(engine, admin_user, monkeypatch, capsys):
    monkeypatch.setattr(cli, "SessionLocal", _factory(engine))
    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_url", "")

    assert cli.main(["--days", "7", "--push"]) == 1

    captured = capsys.readouterr()
    assert "摘要推送失败" in captured.err


def test_cli_push_sends_markdown(engine, admin_user, monkeypatch, capsys):
    captured: dict = {}

    def fake_deliver(report, markdown, output_format=None):
        captured.update(report=report, markdown=markdown, output_format=output_format)
        return True, None

    monkeypatch.setattr(cli, "SessionLocal", _factory(engine))
    monkeypatch.setattr(cli.digest_delivery, "deliver", fake_deliver)

    assert cli.main(["--days", "7", "--push", "--push-format", "json"]) == 0

    assert "摘要已推送" in capsys.readouterr().out
    assert captured["output_format"] == "json"
    assert captured["markdown"].startswith("近 7 天")
