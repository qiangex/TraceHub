"""外部系统接入。"""

from app.core.config import settings

TOKEN_HEADER = {"X-TraceHub-Token": settings.ingest_token}


def test_token_required(client, admin_user):
    response = client.post("/api/v1/integrations/im/wecom/webhook", json={"text": "登录报错"})
    assert response.status_code == 401


def test_im_webhook_creates_item(client, admin_user):
    response = client.post(
        "/api/v1/integrations/im/wecom/webhook",
        json={"text": "登录页报错尽快修复", "sender": "客户张三"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"].startswith("TH-")
    assert body["type"] == "issue"

    item = client.get(f"/api/v1/items/{body['id']}", headers=_login(client)).json()
    assert item["source"] == "wecom:客户张三"


def test_im_webhook_requires_text(client, admin_user):
    response = client.post("/api/v1/integrations/im/dingtalk/webhook", json={}, headers=TOKEN_HEADER)
    assert response.status_code == 400


def test_email_webhook_joins_subject_and_body(client, admin_user):
    response = client.post(
        "/api/v1/integrations/email/webhook",
        json={"from": "客户李四 <li@example.com>", "subject": "客户 A 交付", "text": "导出的 Excel 乱码，下周三前修复"},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["type"] == "issue"

    item = client.get(f"/api/v1/items/{body['id']}", headers=_login(client)).json()
    assert item["source"] == "email:客户李四 <li@example.com>"
    # 主题进了正文，解析出的标题里能看到原文
    assert "乱码" in item["title"]


def test_email_webhook_requires_content(client, admin_user):
    response = client.post("/api/v1/integrations/email/webhook", json={"from": "x@example.com"}, headers=TOKEN_HEADER)
    assert response.status_code == 400


def test_git_webhook_links_commit(client, admin_user):
    item = client.post(
        "/api/v1/integrations/items",
        json={"title": "登录报错"},
        headers=TOKEN_HEADER,
    ).json()

    response = client.post(
        "/api/v1/integrations/git/webhook",
        json={"commits": [{"id": "abc1234567", "message": f"fix: 修复白屏 {item['code']}", "author": "zhang"}]},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200
    assert response.json()["count"] == 1

    logs = client.get(f"/api/v1/items/{item['id']}/logs", headers=_login(client)).json()
    assert any(log["kind"] == "external" and "abc12345" in log["body"] for log in logs)


def test_git_webhook_ignores_unknown_reference(client, admin_user):
    response = client.post(
        "/api/v1/integrations/git/webhook",
        json={"commits": [{"id": "deadbeef", "message": "chore: TH-99999 不存在的记录"}]},
        headers=TOKEN_HEADER,
    )
    assert response.status_code == 200
    assert response.json()["count"] == 0


def _login(client) -> dict[str, str]:
    response = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
