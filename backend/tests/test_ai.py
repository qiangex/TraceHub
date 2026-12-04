"""自然语言解析与 AI 接口。"""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.core.data_scope import DataScope
from app.core.security import hash_password
from app.models import Dept, LibraryDocument, LibraryItemLink, LibraryVersion, Menu, Role, User
from app.services.ai import ingest
from app.services.ai.parser import parse_due_date, parse_text


def test_duplicate_names_require_manual_assignee(
    client,
    auth_headers,
    admin_user,
    db_session,
):
    """重名成员不导致解析失败，也不会被任意指派。"""
    users = [
        User(username=name, display_name="张三", hashed_password="unused", dept_id=admin_user.dept_id)
        for name in ("worker-a", "worker-b")
    ]
    db_session.add_all(users)
    db_session.commit()
    response = client.post(
        "/api/v1/ai/parse", json={"text": "请张三修复登录错误", "use_llm": False}, headers=auth_headers
    )
    assert response.status_code == 200, response.text
    assert response.json()["assignee_id"] is None
    assert any("唯一在职成员" in warning for warning in response.json()["warnings"])
    assert ingest._resolve_user(db_session, "worker-a", None).id == users[0].id
    scope = DataScope(user_id=users[0].id, include_self=True)
    assert ingest._resolve_user(db_session, "张三", scope).id == users[0].id
    users[1].is_active = False
    db_session.commit()
    assert ingest._resolve_user(db_session, "张三", None).id == users[0].id


def test_detect_issue_type_and_priority():
    """验证问题描述会识别为问题并标记高优先级。"""
    result = parse_text("登录页在 Safari 上报错，尽快修复")
    assert result.type == "issue"
    assert result.priority == "high"
    assert "type" in result.matched


def test_detect_requirement_type():
    """验证新增功能描述会识别为需求。"""
    result = parse_text("希望新增一个按项目筛选的导出功能")
    assert result.type == "requirement"


@pytest.mark.parametrize("query", ["最近100000000000000天的问题", "999999999999天后修复登录错误"])
def test_huge_relative_dates_do_not_crash(client, auth_headers, query):
    """超大相对日期数字按无法识别处理，接口不能返回 500。"""
    api = "/api/v1/ai/ask" if query.startswith("最近") else "/api/v1/ai/parse"
    payload = {"question": query, "use_llm": False} if api.endswith("ask") else {"text": query, "use_llm": False}
    response = client.post(api, json=payload, headers=auth_headers)
    assert response.status_code == 200, response.text
    if api.endswith("parse"):
        assert response.json()["due_date"] is None


def test_relative_dates_respect_business_limit():
    """相对日期只接受有限范围，超出上限不参与解析。"""
    assert parse_due_date("3650天后", date(2026, 1, 1)) == date(2026, 1, 1) + timedelta(days=3650)
    assert parse_due_date("3651天后", date(2026, 1, 1)) is None


def test_type_is_decided_by_keyword_count_not_first_match():
    """项目名里的"改版"不该盖过真正的问题描述。"""
    result = parse_text("官网改版：登录页在安卓上偶现白屏，下周四前让张工看下")
    assert result.type == "issue"


def test_requirement_wins_when_it_has_more_signals():
    """验证需求信号更多时不会被单个问题词误判。"""
    result = parse_text("官网改版要支持暗色模式，新增主题切换")
    assert result.type == "requirement"


def test_missing_thing_is_an_issue_not_a_request():
    """邮件里最常见的写法："报表缺少汇总行，希望周三前加上"。"""
    result = parse_text("导出的报表缺少汇总行，希望下周三前加上，谢谢。")
    assert result.type == "issue"


def test_title_drops_leading_project_name():
    """项目名已经单独存了，标题里不必再重复一遍。"""
    result = parse_text("官网改版：登录页白屏", projects=["官网改版"])
    assert result.project_name == "官网改版"
    assert result.title == "登录页白屏"


def test_title_keeps_text_when_only_project_name_given():
    """整句话只有项目名时不能把标题擦成空。"""
    result = parse_text("官网改版", projects=["官网改版"])
    assert result.title


def test_ambiguous_text_falls_back_to_followup():
    """验证信息不足时降级为跟进并降低置信度。"""
    result = parse_text("关于那个事的进展")
    assert result.type == "followup"
    assert result.confidence < 0.5


def test_parse_relative_dates():
    """验证明天、N 天、下周、本周和绝对日期的解析。"""
    today = date(2026, 10, 15)  # 周四
    assert parse_due_date("明天给他", today) == date(2026, 10, 16)
    assert parse_due_date("3 天内处理", today) == date(2026, 10, 18)
    assert parse_due_date("下周五前完成", today) == date(2026, 10, 23)
    assert parse_due_date("本周内反馈", today) == date(2026, 10, 18)
    assert parse_due_date("10月20日之前", today) == date(2026, 10, 20)
    assert parse_due_date("没有任何时间信息") is None


def test_past_month_day_rolls_to_next_year():
    """验证已经过去的月日会顺延到下一年。"""
    today = date(2026, 10, 15)
    assert parse_due_date("1月5日", today) == date(2027, 1, 5)


def test_parse_matches_project_and_assignee():
    """验证文本能同时匹配项目、负责人和截止日期。"""
    result = parse_text(
        "官网改版需要加一个导出功能，让管理员负责，下周三前给",
        projects=["官网改版"],
        users=["管理员"],
    )
    assert result.project_name == "官网改版"
    assert result.assignee_name == "管理员"
    assert result.due_date is not None


def test_title_strips_politeness_prefix():
    """验证标题会去掉“麻烦帮忙”等客套前缀。"""
    result = parse_text("麻烦帮忙看一下登录页白屏的问题")
    assert result.title.startswith("看一下登录页白屏") or result.title.startswith("登录页白屏")


def test_parse_endpoint_returns_draft(client, auth_headers, project):
    """验证解析接口返回规则草稿和命中信息。"""
    response = client.post(
        "/api/v1/ai/parse",
        json={"text": "客户 A 交付需要加导出功能，下周五前给管理员", "use_llm": False},
        headers=auth_headers,
    )
    assert response.status_code == 200, response.text
    draft = response.json()
    assert draft["type"] == "requirement"
    assert draft["source"] == "rule"
    assert draft["due_date"] is not None
    assert draft["title"]


def test_quick_add_creates_item(client, auth_headers, project):
    """验证快速记录会创建台账并保留原文与 AI 元数据。"""
    response = client.post(
        "/api/v1/ai/quick-add",
        json={"text": "登录页报错需要尽快修复", "project_id": project.id, "use_llm": False},
        headers=auth_headers,
    )
    assert response.status_code == 201, response.text
    item = response.json()
    assert item["type"] == "issue"
    assert item["priority"] == "high"
    assert item["project_id"] == project.id
    assert item["raw_text"] == "登录页报错需要尽快修复"
    assert item["ai_meta"]["confidence"] > 0


def test_similar_endpoint_finds_duplicate(client, auth_headers):
    """验证相似接口能找出高相似度的重复记录。"""
    client.post("/api/v1/ledger/items", json={"title": "登录页在 Safari 上白屏"}, headers=auth_headers)
    hits = client.get("/api/v1/ai/similar?title=登录页在 Safari 上白屏", headers=auth_headers).json()
    assert len(hits) == 1
    assert hits[0]["score"] > 0.9


def test_summarize_falls_back_without_model(client, auth_headers):
    """验证没有模型时摘要回退到已有跟进内容。"""
    item = client.post("/api/v1/ledger/items", json={"title": "A"}, headers=auth_headers).json()
    client.post(f"/api/v1/ledger/items/{item['id']}/logs", json={"body": "已联系客户"}, headers=auth_headers)

    response = client.post(f"/api/v1/ai/items/{item['id']}/summarize", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["source"] == "fallback"
    assert "已联系客户" in body["summary"]


def test_library_reader_can_summarize_linked_item(client, auth_headers, admin_user, db_session):
    """验证仅有资料库菜单的读者也能读取已关联记录的摘要。"""
    item = client.post("/api/v1/ledger/items", json={"title": "资料库关联记录"}, headers=auth_headers).json()
    client.post(f"/api/v1/ledger/items/{item['id']}/logs", json={"body": "资料库读者可读的跟进"}, headers=auth_headers)

    document = LibraryDocument(
        title="关联资料",
        dept_id=admin_user.dept_id,
        category="other",
        uploader_id=admin_user.id,
        status="active",
    )
    db_session.add(document)
    db_session.flush()
    version = LibraryVersion(
        document_id=document.id,
        version_no=1,
        original_filename="evidence.md",
        storage_key=f"test/{document.id}/evidence.md",
        extension=".md",
        size=1,
        sha256="0" * 64,
        status="ready",
        preview_status="ready",
        ocr_status="not_needed",
        index_status="lexical",
        uploaded_by=admin_user.id,
    )
    db_session.add(version)
    db_session.flush()
    document.current_version_id = version.id
    db_session.add(
        LibraryItemLink(
            document_id=document.id,
            version_id=version.id,
            item_id=item["id"],
            relation_type="evidence",
            created_by=admin_user.id,
        )
    )

    library_menu = db_session.execute(select(Menu).where(Menu.route_name == "library_documents")).scalar_one()
    role = Role(
        role_name="资料库读者",
        role_key="library-reader",
        role_sort=20,
        data_scope="1",
        status="0",
    )
    role.menus.append(library_menu)
    reader = User(
        username="library-reader",
        display_name="资料库读者",
        hashed_password=hash_password("pass1234"),
        dept=Dept(dept_name="资料库读者部门", ancestors="0", order_num=20, status="0"),
        roles=[role],
    )
    db_session.add(reader)
    db_session.commit()

    login = client.post("/api/v1/system/auth/login", json={"username": "library-reader", "password": "pass1234"})
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.post(f"/api/v1/ai/items/{item['id']}/summarize", headers=headers)
    assert response.status_code == 200, response.text
    assert "资料库读者可读的跟进" in response.json()["summary"]


def test_weekly_report_counts(client, auth_headers):
    """验证周报统计新增记录并输出固定章节。"""
    client.post("/api/v1/ledger/items", json={"title": "本周新增"}, headers=auth_headers)
    report = client.get("/api/v1/ai/weekly-report?days=7", headers=auth_headers).json()
    assert report["stats"]["created"] == 1
    assert report["source"] == "fallback"
    assert "### 本期进展" in report["text"]
    assert "### 工时投入" in report["text"]
    assert "### 需要关注" in report["text"]


def test_weekly_report_does_not_count_canceled_as_completed(client, auth_headers):
    """完成与不做分别计数、展示和筛选。"""
    for title, status in (("完成样例", "done"), ("取消样例", "wont_do")):
        item = client.post("/api/v1/ledger/items", json={"title": title}, headers=auth_headers).json()
        changed = client.post(f"/api/v1/ledger/items/{item['id']}/status", json={"to": status}, headers=auth_headers)
        assert changed.status_code == 200, changed.text
    report = client.get("/api/v1/ai/weekly-report?days=7", headers=auth_headers).json()
    assert report["stats"]["completed"] == report["stats"]["canceled"] == 1
    assert report["stats"]["open"] == 0
    assert len(report["sections"]["已完成"]) == len(report["sections"]["已取消"]) == 1
    assert "完成样例" in report["sections"]["已完成"][0]
    assert "取消样例" in report["sections"]["已取消"][0]


def test_call_log_cleanup_removes_only_expired_bodies(db_session, monkeypatch):
    """清理到期请求和响应正文，保留用量和近期正文，重复执行安全。"""
    from app.core.config import settings
    from app.db.base import utcnow
    from app.models import AiCallLog
    from app.services.ai.call_log import clear_expired_call_log_bodies

    monkeypatch.setattr(settings, "ai_log_body_retention_days", 7)
    now = utcnow()
    rows = [
        AiCallLog(
            request_id=request_id,
            provider_name="复测模型",
            request_body=request_body,
            response_body=response_body,
            total_tokens=12,
            created_at=now - timedelta(days=age),
        )
        for request_id, age, request_body, response_body in (
            ("old-request", 8, "请求", None),
            ("old-response", 8, None, "响应"),
            ("recent", 6, "请求", "响应"),
        )
    ]
    db_session.add_all(rows)
    db_session.commit()

    assert clear_expired_call_log_bodies(db_session) == 2
    assert clear_expired_call_log_bodies(db_session) == 0
    for row in rows:
        db_session.refresh(row)
        assert row.total_tokens == 12
        assert row.provider_name == "复测模型"
    assert all(row.request_body is None and row.response_body is None for row in rows[:2])
    assert (rows[2].request_body, rows[2].response_body) == ("请求", "响应")
