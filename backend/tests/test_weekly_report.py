"""周报草稿的命令行出口。"""

from datetime import date

from sqlalchemy.orm import sessionmaker

from app import weekly_report as cli
from app.models import Item
from app.models.enums import ItemStatus
from app.services.ai.reports import _fallback_report_text, render_markdown


def _factory(engine):
    """构造周报测试数据。"""
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def test_render_markdown_lists_every_section():
    """验证周报 Markdown 包含全部章节。"""
    text = render_markdown(
        {
            "text": "近 7 天：新增 0 条。",
            "sections": {"新增": [], "已完成": ["[TH-1] 修好了"]},
        }
    )
    assert text.startswith("近 7 天：新增 0 条。")
    assert "## 新增\n- 无" in text
    assert "## 已完成\n- [TH-1] 修好了" in text


def test_fallback_report_rounds_average_worklog():
    """验证回退周报会按规则四舍五入平均工时。"""
    text = _fallback_report_text(
        days=14,
        created=0,
        completed=0,
        canceled=0,
        open_items=1,
        overdue=0,
        worklog_days=3.5,
    )
    assert "日均 0.3 人天" in text


def test_cli_prints_markdown(engine, admin_user, monkeypatch, capsys):
    """验证周报命令行会输出 Markdown。"""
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
    """验证周报命令行可以把结果写入文件。"""
    monkeypatch.setattr(cli, "SessionLocal", _factory(engine))
    target = tmp_path / "report.md"

    assert cli.main(["--days", "30", "--json", "--out", str(target)]) == 0

    assert f"已写入 {target}" in capsys.readouterr().out
    assert '"days": 30' in target.read_text(encoding="utf-8")
