"""外部工单同步：编号对齐 + 状态翻译 + 出站推送。"""

from app.core.config import settings
from app.services import ticket_sync

TOKEN_HEADER = {"X-TraceHub-Token": settings.ingest_token}


def _new_item(client, **extra) -> dict:
    payload = {"title": "登录页白屏"}
    payload.update(extra)
    response = client.post("/api/v1/integrations/items", json=payload, headers=TOKEN_HEADER)
    assert response.status_code == 200, response.text
    return response.json()


def test_webhook_binds_external_ref_and_translates_status(client, admin_user, auth_headers):
    item = _new_item(client)

    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={
            "system": "jira",
            "external_id": "PROJ-7",
            "code": item["code"],
            "status": "In Progress",
            "assignee": "张工",
            "comment": "客户催过一次",
            "url": "https://jira.example.com/browse/PROJ-7",
        },
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["linked"] is True
    assert body["status_changed"] is True
    assert body["external_ref"] == "jira:PROJ-7"

    detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
    assert detail["external_ref"] == "jira:PROJ-7"
    assert detail["status"] == "in_progress"
    externals = [log for log in detail["logs"] if log["kind"] == "external"]
    assert any("jira:PROJ-7" in log["body"] and "客户催过一次" in log["body"] for log in externals)


def test_webhook_finds_item_by_external_ref(client, admin_user, auth_headers):
    item = _new_item(client, title="导出乱码", external_ref="zentao:3412")

    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"external_ref": "zentao:3412", "status": "已解决", "event": "状态变更"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == item["code"]
    assert body["linked"] is False
    assert body["external_ref"] == "zentao:3412"

    detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
    assert detail["status"] == "done"
    assert detail["completed_at"] is not None


def test_webhook_keeps_status_when_alias_unknown(client, admin_user, auth_headers):
    item = _new_item(client, external_ref="jira:PROJ-9")

    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"external_ref": "jira:PROJ-9", "status": "等待客户确认", "comment": "挂起中"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200, response.text
    assert response.json()["status_changed"] is False

    detail = client.get(f"/api/v1/items/{item['id']}", headers=auth_headers).json()
    assert detail["status"] == "pending"
    assert any("等待客户确认" in log["body"] for log in detail["logs"])


def test_webhook_requires_a_way_to_locate_the_item(client, admin_user):
    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"status": "Done"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 422


def test_webhook_returns_404_for_unknown_reference(client, admin_user):
    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"external_ref": "jira:NOPE-1", "status": "Done"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 404


def test_webhook_refuses_silent_rebind(client, admin_user):
    item = _new_item(client, external_ref="jira:PROJ-7")

    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"code": item["code"], "system": "zentao", "external_id": "999", "status": "Done"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 409
    assert "jira:PROJ-7" in response.json()["detail"]


def test_outbound_push_carries_code_and_status(client, admin_user, monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(settings, "ticket_sync_url", "http://peer.example.com/hook")
    monkeypatch.setattr(ticket_sync, "_post_json", lambda url, payload, headers: sent.append(payload) or True)

    item = _new_item(client, external_ref="jira:PROJ-11")
    assert sent[-1]["event"] == "created"

    client.post(f"/api/v1/items/{item['id']}/status", json={"to": "done"}, headers=_headers(client))
    assert sent[-1]["event"] == "status_changed"
    assert sent[-1]["code"] == item["code"]
    assert sent[-1]["external_ref"] == "jira:PROJ-11"
    assert sent[-1]["status"] == "done"


def test_outbound_skipped_without_url(client, admin_user, monkeypatch):
    sent: list[dict] = []
    monkeypatch.setattr(ticket_sync, "_post_json", lambda url, payload, headers: sent.append(payload) or True)
    assert settings.ticket_sync_url == ""

    item = _new_item(client, external_ref="jira:PROJ-12")
    response = client.post(f"/api/v1/items/{item['id']}/status", json={"to": "done"}, headers=_headers(client))
    assert response.status_code == 200
    assert sent == []


def test_external_event_is_not_pushed_back(client, admin_user, monkeypatch):
    """外部推过来的变化不再反向推出去，否则两边会互相触发。"""
    sent: list[dict] = []
    monkeypatch.setattr(settings, "ticket_sync_url", "http://peer.example.com/hook")
    monkeypatch.setattr(ticket_sync, "_post_json", lambda url, payload, headers: sent.append(payload) or True)
    _new_item(client, external_ref="jira:PROJ-13")
    sent.clear()

    response = client.post(
        "/api/v1/integrations/tickets/webhook",
        json={"external_ref": "jira:PROJ-13", "status": "Done"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200
    assert response.json()["status_changed"] is True
    assert sent == []


def test_resolve_status_aliases():
    assert ticket_sync.resolve_status("To Do") == "pending"
    assert ticket_sync.resolve_status("in_progress") == "in_progress"
    assert ticket_sync.resolve_status("已完成") == "done"
    assert ticket_sync.resolve_status("Won't Fix") == "wont_do"
    assert ticket_sync.resolve_status("激活") == "pending"
    assert ticket_sync.resolve_status("等待客户确认") is None
    assert ticket_sync.resolve_status(None) is None


def test_parse_ref_without_system():
    assert ticket_sync.parse_ref("jira:PROJ-1") == ("jira", "PROJ-1")
    assert ticket_sync.parse_ref("Jira:PROJ-1") == ("jira", "PROJ-1")
    assert ticket_sync.parse_ref("3412") == ("", "3412")
    assert ticket_sync.parse_ref("jira:") is None
    assert ticket_sync.parse_ref("  ") is None
    assert ticket_sync.build_ref("Jira", " PROJ-1 ") == "jira:PROJ-1"


def _headers(client) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
