"""日历订阅（ICS）。"""

from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models import Menu
from app.services import ics_service


@pytest.fixture(autouse=True)
def feed_token(monkeypatch):
    """默认打开订阅入口，只有专门测"未配置"的用例会关掉它。"""
    monkeypatch.setattr(settings, "calendar_token", "feed-token-0123456789abcdef0123456789")


def create_item(client, headers, **overrides):
    payload = {"title": "记录", "type": "requirement"}
    payload.update(overrides)
    response = client.post("/api/v1/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_escape_text_follows_rfc5545():
    # 只有 ASCII 的逗号、分号、反斜杠和换行需要转义，中文全角标点原样保留
    assert ics_service.escape_text("客户A,交付;别忘\\了\n换行") == "客户A\\,交付\\;别忘\\\\了\\n换行"
    assert ics_service.escape_text("客户 A，交付") == "客户 A，交付"


def test_fold_line_keeps_every_line_within_limit():
    folded = ics_service.fold_line("SUMMARY:" + "很长的标题内容" * 20)
    assert "\r\n " in folded
    for line in folded.split("\r\n"):
        assert len(line.encode("utf-8")) <= ics_service.MAX_LINE_OCTETS


def test_calendar_is_all_day_event(client, auth_headers):
    item = create_item(client, auth_headers, title="下周一交付", due_date="2026-10-19")
    body = build_feed(client, auth_headers)

    assert body.startswith("BEGIN:VCALENDAR\r\n")
    assert body.endswith("END:VCALENDAR\r\n")
    assert f"UID:tracehub-item-{item['id']}@tracehub" in body
    assert "DTSTART;VALUE=DATE:20261019" in body
    # 全天事件的结束日期往后挪一天，日历才会画成一天
    assert "DTEND;VALUE=DATE:20261020" in body
    assert "SUMMARY:[TH-" in body


def test_calendar_skips_closed_and_undated_items(client, auth_headers):
    done = create_item(client, auth_headers, title="已完成", due_date="2026-10-19")
    client.post(f"/api/v1/items/{done['id']}/status", json={"to": "done"}, headers=auth_headers)
    create_item(client, auth_headers, title="没有截止日期")

    body = build_feed(client, auth_headers)
    assert "已完成" not in body
    assert "没有截止日期" not in body


def test_calendar_can_drop_overdue(client, auth_headers):
    past = (date.today() - timedelta(days=3)).isoformat()
    create_item(client, auth_headers, title="已经超期", due_date=past)

    assert "已经超期" in build_feed(client, auth_headers)
    assert "已经超期" not in build_feed(client, auth_headers, {"include_overdue": "false"})


def test_calendar_feed_is_closed_without_token_config(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "calendar_token", "")
    response = client.get("/api/v1/calendar/items.ics?token=whatever")
    assert response.status_code == 403


def test_calendar_feed_rejects_wrong_token(client, auth_headers):
    response = client.get("/api/v1/calendar/items.ics?token=nope")
    assert response.status_code == 401


def test_status_returns_subscribable_url(client, auth_headers):
    body = client.get("/api/v1/calendar/status", headers=auth_headers).json()
    assert body["enabled"] is True
    token = parse_qs(urlparse(body["url"]).query)["token"][0]
    assert token != "feed-token"
    assert build_feed(client, auth_headers) != ""


def test_status_reports_disabled_when_token_missing(client, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "calendar_token", "")
    body = client.get("/api/v1/calendar/status", headers=auth_headers).json()
    assert body == {"enabled": False, "url": None}


def test_status_requires_login(client, auth_headers):
    assert client.get("/api/v1/calendar/status").status_code == 401


def test_feed_stops_working_after_menu_permission_is_revoked(
    client,
    auth_headers,
    db_session,
    admin_user,
):
    create_item(client, auth_headers, title="撤权后不可见", due_date="2026-10-19")
    status_response = client.get("/api/v1/calendar/status", headers=auth_headers)
    token = parse_qs(urlparse(status_response.json()["url"]).query)["token"][0]

    admin_role = admin_user.roles[0]
    ledger_menu = db_session.execute(
        select(Menu).where(Menu.route_name == "records_ledger")
    ).scalar_one()
    admin_role.menus = [menu for menu in admin_role.menus if menu.id != ledger_menu.id]
    db_session.commit()

    response = client.get("/api/v1/calendar/items.ics", params={"token": token})
    assert response.status_code == 403
    assert response.json()["detail"] == "没有访问该功能的菜单权限"


def build_feed(client, headers: dict[str, str], params: dict[str, str] | None = None) -> str:
    status = client.get("/api/v1/calendar/status", headers=headers)
    assert status.status_code == 200, status.text
    url = status.json()["url"]
    token = parse_qs(urlparse(url).query)["token"][0]
    response = client.get("/api/v1/calendar/items.ics", params={"token": token, **(params or {})})
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/calendar")
    return response.text


def test_build_calendar_is_deterministic(client, auth_headers, db_session):
    """纯函数层：同一个时间点生成两次结果一致，便于缓存与比对。"""
    from sqlalchemy import select

    from app.models import Item

    create_item(client, auth_headers, title="固定时间", due_date="2026-12-01")
    items = list(db_session.execute(select(Item)).scalars())
    stamp = datetime(2026, 10, 16, 12, 0, 0)

    first = ics_service.build_calendar(items, now=stamp)
    second = ics_service.build_calendar(items, now=stamp)
    assert first == second
    assert "DTSTAMP:20261016T120000Z" in first
