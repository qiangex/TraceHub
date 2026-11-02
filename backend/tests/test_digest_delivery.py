"""摘要外送：格式、鉴权和失败路径。"""

import httpx

from app.services import digest_delivery

REPORT = {
    "text": "近 7 天：新增 1 条。",
    "stats": {"days": 7, "created": 1},
    "sections": {"新增": ["[TH-1] 登录报错"]},
}
MARKDOWN = "# 周报\n\n近 7 天：新增 1 条。\n"


def test_build_payload_markdown_and_json():
    assert digest_delivery.build_payload(REPORT, MARKDOWN, "markdown") == {
        "format": "markdown",
        "text": MARKDOWN,
    }
    assert digest_delivery.build_payload(REPORT, MARKDOWN, "json")["report"] == REPORT


def test_build_payload_rejects_unknown_format():
    try:
        digest_delivery.build_payload(REPORT, MARKDOWN, "xml")
    except ValueError as exc:
        assert "xml" in str(exc)
    else:
        raise AssertionError("未知格式应报错")


def test_deliver_without_url_is_a_clear_failure(monkeypatch):
    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_url", "")
    delivered, error = digest_delivery.deliver(REPORT, MARKDOWN)
    assert delivered is False
    assert "DIGEST_WEBHOOK_URL" in error


def test_deliver_posts_token_and_format(monkeypatch):
    captured: dict = {}

    def fake_post(url, *, json, headers, timeout):
        captured.update(url=url, json=json, headers=headers, timeout=timeout)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_url", "https://example.test/hook")
    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_token", "secret")
    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_format", "markdown")
    monkeypatch.setattr(digest_delivery.httpx, "post", fake_post)

    delivered, error = digest_delivery.deliver(REPORT, MARKDOWN)

    assert (delivered, error) == (True, None)
    assert captured["url"] == "https://example.test/hook"
    assert captured["headers"]["X-TraceHub-Token"] == "secret"
    assert captured["json"] == {"format": "markdown", "text": MARKDOWN}


def test_deliver_returns_http_failure(monkeypatch):
    def fake_post(url, **_):
        return httpx.Response(500, request=httpx.Request("POST", url))

    monkeypatch.setattr(digest_delivery.settings, "digest_webhook_url", "https://example.test/hook")
    monkeypatch.setattr(digest_delivery.httpx, "post", fake_post)

    delivered, error = digest_delivery.deliver(REPORT, MARKDOWN)

    assert delivered is False
    assert error
