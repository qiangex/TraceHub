"""文档导入：Markdown / Word / Excel 解析成草稿，确认后入库。"""

import io

PARSE_API = "/api/v1/documents/parse"
COMMIT_API = "/api/v1/documents/commit"
OPTIONS_API = "/api/v1/documents/options"

# 结构和真实的 0001_CDAS记录反馈的问题.md 一致：日期分组 + 勾选条目 + 尾巴上的元信息
SAMPLE_MD = """# 1、问题记录

## 2026-04-03 周四 下午

- [x] 组件增加电子原文校验并记录失败原文的日志信息（3天）【**提出人：王潇雨 **  **处理时间：2025-04-16**】
- [x] 档案数据不同门类间的关联显示附件，需要动态配置条件（6天）【**腾讯会议** **提出人：黄姐**】

## 2026-04-27 周一 下午【报5天工时】

- [x] 接收平台某文件存在A、B、C三个版本（0.5天）

	【**中转：张姐 ** 微信   **完成时间：2026-07-20】**】

# 3、统计工时

```
2025年2月开发量
1、标准化接口迁移至通用归档接口（10天）
```
"""


def _upload(client, headers, content: bytes, filename: str, **params):
    return client.post(
        PARSE_API,
        files={"file": (filename, io.BytesIO(content), "application/octet-stream")},
        params=params,
        headers=headers,
    )


def test_document_options(client, auth_headers):
    response = client.get(OPTIONS_API, headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["max_upload_mb"] > 0
    assert ".docx" in body["supported_extensions"]
    assert body["legacy_extensions"][".doc"] == ".docx"
    assert isinstance(body["llm_available"], bool)


def test_parse_markdown_structure(client, auth_headers):
    response = _upload(client, auth_headers, SAMPLE_MD.encode("utf-8"), "问题记录.md")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["file_type"] == "md"
    # 「统计工时」区块里的列表和代码块不算条目
    assert body["entry_count"] == 3
    entries = body["entries"]

    first = entries[0]
    assert first["title"] == "组件增加电子原文校验并记录失败原文的日志信息"
    assert first["status"] == "done"
    assert first["estimated_days"] == 3.0
    assert first["occurred_on"] == "2026-04-03"
    assert first["completed_on"] == "2025-04-16"
    assert "王潇雨" in first["source"]
    # 类型走的是记录录入那一套关键词规则，这里只确认它真的被判过
    assert first["type"] in {"requirement", "issue", "followup"}

    second = entries[1]
    assert second["estimated_days"] == 6.0
    assert "黄姐" in second["source"]
    # 没有任何倾向性关键词的条目落到「待跟进」，和录入页的口径一致
    assert entries[2]["type"] == "followup"

    # 人天写在分组标题上的那条要给出提示，让人确认归属
    third = entries[2]
    assert third["group_days"] == 5.0
    assert third["estimated_days"] == 0.5
    assert third["completed_on"] == "2026-07-20"
    assert "2026-04-27" in third["group"]
    assert third["warning"]


def test_markdown_title_uses_semantic_excerpt_not_truncation(client, auth_headers):
    rename = (
        "修改档案利用方式的中文名称（系统所有位置，包括但不限于两类借阅申请单、借阅台账、"
        "借阅办理、待归还台账、流程条件配置等所有出现过利用方式的地方）：浏览改为【在线浏览】，"
        "下载改为【文件下载】，原件改为【实体借出】。"
    )
    detect = (
        "在普通用户发起借阅申请单时，以及档案管理员将文件目录挂接到无文件目录借阅申请单中时，"
        "用户点击“提交”或“有资源，提交审批”时，系统自动进行借阅密级检测，"
        "检测单据密级和所有使用人密级情况。"
    )
    content = f"""# 问题记录

## 2026-10-15 周四

- [x] {rename}
- [ ] {detect}
"""
    response = _upload(client, auth_headers, content.encode("utf-8"), "借阅需求.md")
    assert response.status_code == 200, response.text
    titles = [entry["title"] for entry in response.json()["entries"]]

    assert titles == [
        "修改档案利用方式的中文名称",
        (
            "在普通用户发起借阅申请单时，以及档案管理员将文件目录挂接到无文件目录借阅申请单中时，"
            "系统自动进行借阅密级检测"
        ),
    ]
    assert all(len(title) <= 60 for title in titles)


def test_markdown_image_is_kept_as_visible_placeholder(client, auth_headers):
    content = """## 2026-10-15 周四

- [x] 归档审核，数据移动，详细需求见图片描述

  ![归档审核数据移动](/Users/demo/typora/归档审核.jpg)
"""
    response = _upload(client, auth_headers, content.encode("utf-8"), "带图片.md")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["entries"][0]["description"].endswith("[图片：归档审核数据移动]")
    assert any("1 张图片" in warning for warning in body["warnings"])


def test_parse_rejects_old_and_unknown_formats(client, auth_headers):
    legacy = _upload(client, auth_headers, b"\xd0\xcf\x11\xe0", "接口规范.doc")
    assert legacy.status_code == 400
    assert "docx" in legacy.json()["detail"]

    unknown = _upload(client, auth_headers, b"binary", "安装包.zip")
    assert unknown.status_code == 400


def test_parse_docx(client, auth_headers):
    from docx import Document

    document = Document()
    document.add_paragraph("档案全在线借阅需求")
    document.add_paragraph("新增需求")
    document.add_paragraph("借阅台账模块增加“查阅时间”、“查阅人”字段 【3天】")
    document.add_paragraph("借阅申请单版式调整：")
    document.add_paragraph("①无文件目录借阅申请单不显示并且不用填写“档案门类”。")
    document.add_paragraph("②借阅申请单在“使用人”旁边增加密级提示。")
    document.add_paragraph("借阅申请单使用人下方增加默认使用人说明。")
    document.add_paragraph("修改院本部档案系统首页表述。")
    buffer = io.BytesIO()
    document.save(buffer)

    response = _upload(client, auth_headers, buffer.getvalue(), "借阅需求.docx")
    assert response.status_code == 200, response.text
    body = response.json()

    titles = [entry["title"] for entry in body["entries"]]
    assert "借阅台账模块增加“查阅时间”、“查阅人”字段" in titles
    assert any(entry["estimated_days"] == 3.0 for entry in body["entries"])
    # 短标题当分组，不生成条目
    assert "新增需求" not in titles
    assert any(entry["group"] == "新增需求" for entry in body["entries"])
    # ① / ② / 无序号说明并进同一个版式调整需求，不拆成多条
    style_entry = next(entry for entry in body["entries"] if entry["title"] == "借阅申请单版式调整")
    assert "①" in style_entry["description"]
    assert "②" in style_entry["description"]
    assert "默认使用人说明" in style_entry["description"]
    assert "修改院本部档案系统首页表述" in titles


def test_parse_xlsx(client, auth_headers):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["工作内容拆分", "子模块/拆分项", "工作量（人天）", "备注"])
    sheet.append(["角色权限配置开发", "允许“财务人员”角色查看“档案数据”模块", 1, ""])
    sheet.append(["", "权限细化调整、验证权限准确性", None, ""])
    sheet.append(["会计凭证关联查询显示开发", "关联逻辑开发（年度+凭证号）", 6, ""])
    sheet.append(["合计", "", 7, ""])
    buffer = io.BytesIO()
    workbook.save(buffer)

    response = _upload(client, auth_headers, buffer.getvalue(), "工作量评估.xlsx")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["file_type"] == "xlsx"
    assert body["entry_count"] == 2
    first, second = body["entries"]
    assert first["title"] == "角色权限配置开发"
    assert first["estimated_days"] == 1.0
    # 子项并进描述里
    assert "权限细化调整" in first["description"]
    assert second["estimated_days"] == 6.0


def test_commit_creates_items_and_worklogs(client, auth_headers, project):
    payload = {
        "project_id": project.id,
        "create_worklogs": True,
        "entries": [
            {
                "title": "档案数据回收站加清空按钮",
                "type": "requirement",
                "description": "一键清空回收站",
                "estimated_days": 2,
                "occurred_on": "2025-03-25",
                "completed_on": "2025-03-26",
                "work_days": 2,
                "work_date": "2025-03-27",
                "status": "done",
            },
            {"title": "不需要报工时的一条", "estimated_days": 1},
        ],
    }
    response = client.post(COMMIT_API, json=payload, headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["created"] == 2
    assert body["worklogs"] == 1

    first = body["items"][0]
    detail = client.get(f"/api/v1/items/{first['id']}", headers=auth_headers).json()
    assert detail["estimated_days"] == 2.0
    assert detail["actual_days"] == 2.0
    assert detail["project_id"] == project.id
    # 文档里的日期回填成创建时间，而不是导入当天
    assert detail["created_at"].startswith("2025-03-25")
    assert detail["completed_at"].startswith("2025-03-26")

    ledger = client.get("/api/v1/items", params={"q": "回收站加清空按钮"}, headers=auth_headers).json()
    assert ledger["total"] == 1


def test_parse_then_commit_roundtrip(client, auth_headers):
    parsed = _upload(client, auth_headers, SAMPLE_MD.encode("utf-8"), "问题记录.md").json()
    entries = [
        {
            "title": entry["title"],
            "description": entry["description"],
            "occurred_on": entry["occurred_on"],
            "estimated_days": entry["estimated_days"],
            "work_days": entry["days"],
        }
        for entry in parsed["entries"]
    ]
    response = client.post(COMMIT_API, json={"entries": entries}, headers=auth_headers)
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 3
    assert response.json()["worklogs"] == 3


# 没有固定格式的一段文字：规则切不出条目，正好用来验大模型兜底那条路
MESSY_TEXT = """这周的会开完了，几个事记一下。

财务那边说角色权限不对，财务人员看不到档案数据模块，要放开，张姐说给一天。

还有凭证和回单、发票的关联查询，要支持跨年度，工作量评估给了六个人天，已经做完了，7月18号完成的。
"""


def test_ai_fallback_when_rules_find_nothing(client, auth_headers, monkeypatch):
    from app.core.config import settings
    from app.services.documents import llm

    monkeypatch.setattr(settings, "ai_provider", "openai", raising=False)
    monkeypatch.setattr(settings, "ai_api_key", "test-key", raising=False)
    monkeypatch.setattr(
        llm,
        "chat_json",
        lambda system, user, **kwargs: {
            "entries": [
                {
                    "title": "财务人员看不到档案数据模块",
                    "type": "issue",
                    "description": "财务人员角色需要能查看档案数据模块",
                    "days": 1,
                    "source": "提出人：张姐（会议）",
                    "status": "pending",
                    "occurred_on": "2026-07-10",
                },
                {
                    "title": "会计凭证与回单发票跨年度关联查询",
                    "type": "requirement",
                    "days": 6,
                    "status": "done",
                    "completed_on": "2026-07-18",
                },
            ]
        },
    )

    response = _upload(client, auth_headers, MESSY_TEXT.encode("utf-8"), "会议纪要.txt")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["source"] == "llm"
    assert body["llm_available"] is True
    assert body["entry_count"] == 2

    first = body["entries"][0]
    assert first["title"] == "财务人员看不到档案数据模块"
    assert first["type"] == "issue"
    assert first["estimated_days"] == 1.0
    assert first["occurred_on"] == "2026-07-10"
    assert first["warning"]

    second = body["entries"][1]
    assert second["status"] == "done"
    assert second["completed_on"] == "2026-07-18"
    assert second["estimated_days"] == 6.0


def test_rule_mode_never_calls_the_model(client, auth_headers, monkeypatch):
    from app.core.config import settings
    from app.services.documents import llm

    monkeypatch.setattr(settings, "ai_provider", "openai", raising=False)
    monkeypatch.setattr(settings, "ai_api_key", "test-key", raising=False)

    def _explode(system, user):
        raise AssertionError("mode=rule 时不应该调用大模型")

    monkeypatch.setattr(llm, "chat_json", _explode)

    response = _upload(client, auth_headers, MESSY_TEXT.encode("utf-8"), "会议纪要.txt", mode="rule")
    assert response.status_code == 200, response.text
    assert response.json()["entry_count"] == 0
    assert response.json()["source"] == "rule"


def test_without_model_key_it_still_works(client, auth_headers):
    """没配大模型时，干净格式照常解析，只是拿不到兜底。"""
    body = _upload(client, auth_headers, SAMPLE_MD.encode("utf-8"), "问题记录.md").json()
    assert body["source"] == "rule"
    assert body["llm_available"] is False
    assert body["entry_count"] == 3
