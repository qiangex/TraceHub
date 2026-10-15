"""提醒计算与问答式检索。"""

from datetime import date, timedelta

from sqlalchemy import select

from app.db.base import utcnow
from app.models import Item


def create_item(client, headers, **overrides):
    payload = {"title": "记录", "type": "issue"}
    payload.update(overrides)
    response = client.post("/api/v1/items", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def backdate_activity(db_session, item_id: int, days: int) -> None:
    """把最后活动时间往前挪，用来构造"停滞"场景。"""
    item = db_session.execute(select(Item).where(Item.id == item_id)).scalar_one()
    item.last_activity_at = utcnow() - timedelta(days=days)
    db_session.commit()


class TestReminders:
    def test_overdue_and_due_today(self, client, auth_headers, admin_user):
        create_item(
            client,
            auth_headers,
            title="已经拖了",
            assignee_id=admin_user.id,
            due_date=(date.today() - timedelta(days=3)).isoformat(),
        )
        create_item(
            client,
            auth_headers,
            title="今天到期",
            assignee_id=admin_user.id,
            due_date=date.today().isoformat(),
        )
        create_item(
            client,
            auth_headers,
            title="两天后到期",
            assignee_id=admin_user.id,
            due_date=(date.today() + timedelta(days=2)).isoformat(),
        )

        response = client.get("/api/v1/reminders", headers=auth_headers)
        assert response.status_code == 200, response.text
        body = response.json()

        assert body["summary"]["overdue"] == 1
        assert body["summary"]["due_today"] == 1
        assert body["summary"]["due_soon"] == 1
        assert body["summary"]["total"] == 3

        kinds = [entry["kind"] for entry in body["items"]]
        # 超期排最前面
        assert kinds[0] == "overdue"
        assert body["items"][0]["level"] == "danger"
        assert "已超期 3 天" in body["items"][0]["title"]

    def test_stale_detection(self, client, auth_headers, db_session, admin_user):
        item = create_item(client, auth_headers, title="没人管了", assignee_id=admin_user.id)
        backdate_activity(db_session, item["id"], days=30)

        response = client.get("/api/v1/reminders?stale_days=14", headers=auth_headers)
        body = response.json()
        assert body["summary"]["stale"] == 1
        assert body["items"][0]["kind"] == "stale"

    def test_closed_items_are_not_reminded(self, client, auth_headers, admin_user):
        item = create_item(
            client,
            auth_headers,
            title="已经完成的",
            assignee_id=admin_user.id,
            due_date=(date.today() - timedelta(days=10)).isoformat(),
            status="done",
        )
        assert item["status"] == "done"

        body = client.get("/api/v1/reminders", headers=auth_headers).json()
        assert body["summary"]["total"] == 0

    def test_scope_mine_excludes_others(self, client, auth_headers, db_session):
        create_item(client, auth_headers, title="没人负责", due_date=date.today().isoformat())

        mine = client.get("/api/v1/reminders?scope=mine", headers=auth_headers).json()
        assert mine["summary"]["total"] == 0

        everything = client.get("/api/v1/reminders?scope=all", headers=auth_headers).json()
        assert everything["summary"]["due_today"] == 1

    def test_horizon_window(self, client, auth_headers, admin_user):
        create_item(
            client,
            auth_headers,
            title="五天后到期",
            assignee_id=admin_user.id,
            due_date=(date.today() + timedelta(days=5)).isoformat(),
        )
        near = client.get("/api/v1/reminders?horizon_days=3", headers=auth_headers).json()
        assert near["summary"]["due_soon"] == 0

        far = client.get("/api/v1/reminders?horizon_days=7", headers=auth_headers).json()
        assert far["summary"]["due_soon"] == 1

    def test_requires_auth(self, client):
        assert client.get("/api/v1/reminders").status_code == 401


class TestAsk:
    def test_detects_type_status_and_project(self, client, auth_headers, project):
        create_item(client, auth_headers, title="导出乱码", type="issue", project_id=project.id, status="pending")
        create_item(client, auth_headers, title="加个筛选", type="issue", project_id=project.id, status="done")
        create_item(client, auth_headers, title="别的需求", type="requirement", project_id=project.id)

        response = client.post(
            "/api/v1/ai/ask",
            json={"question": "测试项目还有哪些没闭环的问题", "use_llm": False},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        body = response.json()

        assert "项目：测试项目" in body["conditions"]
        assert "类型：整改问题" in body["conditions"]
        assert "状态：未闭环" in body["conditions"]
        assert body["total"] == 1
        assert body["items"][0]["title"] == "导出乱码"
        assert body["source"] == "rule"

    def test_detects_assignee(self, client, auth_headers, admin_user):
        create_item(client, auth_headers, title="他负责的", assignee_id=admin_user.id)
        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "管理员负责的记录有哪些", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert "负责人：管理员" in body["conditions"]
        assert body["total"] == 1

    def test_detects_overdue(self, client, auth_headers, admin_user):
        create_item(
            client,
            auth_headers,
            title="拖了很久",
            assignee_id=admin_user.id,
            due_date=(date.today() - timedelta(days=5)).isoformat(),
        )
        create_item(client, auth_headers, title="没截止日期")

        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "有哪些超期的", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert "只看已超期" in body["conditions"]
        assert body["total"] == 1

    def test_falls_back_to_keyword(self, client, auth_headers):
        create_item(client, auth_headers, title="Safari 白屏问题")
        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "Safari 白屏", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert body["conditions"] == ["关键词：Safari 白屏"]
        assert body["total"] == 1

    def test_no_hit_is_explained_not_hallucinated(self, client, auth_headers):
        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "火箭发射进度", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert body["total"] == 0
        assert body["items"] == []
        assert "没有查到" in body["answer"]

    def test_answer_lists_records_with_code(self, client, auth_headers):
        item = create_item(client, auth_headers, title="接口超时", due_date=date.today().isoformat())
        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "今天到期的记录", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert item["code"] in body["answer"]
        assert "接口超时" in body["answer"]

    def test_query_is_reusable_for_list(self, client, auth_headers, project):
        create_item(client, auth_headers, title="可复用的查询", type="issue", project_id=project.id)
        create_item(client, auth_headers, title="不该出现", type="requirement")

        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "测试项目的问题", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert body["query"]["project_id"] == project.id
        assert body["query"]["type"] == ["issue"]

        # 回传的 query 直接拼到列表接口上，结果要一致
        listed = client.get("/api/v1/items", params=body["query"], headers=auth_headers).json()
        assert listed["total"] == body["total"] == 1

    def test_time_word_scopes_due_date_when_talking_about_due(self, client, auth_headers):
        """「今天到期」应该按截止日期查，而不是按创建时间。"""
        create_item(client, auth_headers, title="今天到期", due_date=date.today().isoformat())
        create_item(
            client,
            auth_headers,
            title="下周才到期",
            due_date=(date.today() + timedelta(days=7)).isoformat(),
        )

        body = client.post(
            "/api/v1/ai/ask",
            json={"question": "今天到期的记录", "use_llm": False},
            headers=auth_headers,
        ).json()
        assert "到期时间：今天" in body["conditions"]
        assert body["total"] == 1
        assert body["items"][0]["title"] == "今天到期"
        assert body["query"]["due_after"] == date.today().isoformat()

        listed = client.get("/api/v1/items", params=body["query"], headers=auth_headers).json()
        assert listed["total"] == 1

    def test_requires_auth(self, client):
        response = client.post("/api/v1/ai/ask", json={"question": "有什么"})
        assert response.status_code == 401
