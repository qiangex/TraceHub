"""资料导入：Markdown / Word / Excel 解析成草稿，确认后入库。"""

import base64
import io
import json
import zipfile

from fastapi import HTTPException
from sqlalchemy import select

from app.core.data_scope import resolve_data_scope
from app.db.session import get_db
from app.main import app as fastapi_app
from app.models import AiProvider, User
from app.schemas.library.import_parse import (
    LibraryImportCommitRequest,
)
from app.schemas.library.import_parse import (
    LibraryImportCommitResult as DocumentCommitResult,
)
from app.schemas.library.import_parse import (
    LibraryImportEntry as ParsedEntry,
)
from app.services.library.parsing import commit_entries, parse_document

OPTIONS_API = "/api/v1/library/import-tasks/options"
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Wl6sAAAAASUVORK5CYII="
)

# 覆盖日期分组 + 勾选条目 + 尾巴上的元信息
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


class ServiceResponse:
    """模拟服务层响应对象，供模型调用补丁使用。"""
    def __init__(self, status_code: int, body: dict):
        """保存状态码和响应体。"""
        self.status_code = status_code
        self.body = body

    @property
    def text(self) -> str:
        """把预设响应体序列化为文本。"""
        return json.dumps(self.body, ensure_ascii=False)

    def json(self) -> dict:
        """返回预设响应体。"""
        return self.body


def _db_and_actor(client):
    """创建数据库会话和管理员上下文。"""
    db = next(fastapi_app.dependency_overrides[get_db]())
    actor = db.execute(select(User).where(User.username == "admin")).scalar_one()
    return db, actor


def _upload(client, headers, content: bytes, filename: str, **params):
    """上传测试文档并返回上传结果。"""
    del headers
    db, actor = _db_and_actor(client)
    try:
        result = parse_document(
            db,
            filename,
            content,
            params.get("project_id"),
            mode=params.get("mode", "auto"),
            data_scope=resolve_data_scope(db, actor),
            user_id=actor.id,
        )
    except HTTPException as exc:
        return ServiceResponse(exc.status_code, {"detail": exc.detail})
    return ServiceResponse(200, result.model_dump(mode="json"))


def test_parsed_entry_normalizes_day_values_to_half_day_steps():
    """验证解析草稿的人天统一按半天步进取整。"""
    for raw, expected in ((0.1, 0.5), (0.7, 0.5), (1.2, 1.0), (2.26, 2.5)):
        entry = ParsedEntry(
            title="带小数人天的草稿",
            estimated_days=raw,
            days=raw,
            group_days=raw,
        )
        assert entry.estimated_days == expected
        assert entry.days == expected
        assert entry.group_days == expected


def _commit(client, headers, payload: dict):
    """提交解析草稿并返回入库结果。"""
    del headers
    db, actor = _db_and_actor(client)
    try:
        result = commit_entries(
            db,
            LibraryImportCommitRequest.model_validate(payload),
            actor,
            data_scope=resolve_data_scope(db, actor),
        )
    except HTTPException as exc:
        return ServiceResponse(exc.status_code, {"detail": exc.detail})
    return ServiceResponse(
        200,
        DocumentCommitResult.model_validate(result).model_dump(mode="json"),
    )


def _enable_llm(client) -> None:
    """启用测试用 LLM 配置。"""
    db, _ = _db_and_actor(client)
    db.add(
        AiProvider(
            name="测试默认模型",
            provider_type="local",
            base_url="http://127.0.0.1:11434/v1",
            current_model="qwen2.5:7b",
            timeout_seconds=30,
            is_active=True,
            role="default",
        )
    )
    db.commit()


def test_document_options(client, auth_headers):
    """验证文档解析选项返回格式限制和模型可用性。"""
    response = client.get(OPTIONS_API, headers=auth_headers)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["max_upload_mb"] > 0
    assert ".docx" in body["supported_extensions"]
    assert body["legacy_extensions"][".doc"] == ".docx"
    assert isinstance(body["llm_available"], bool)


def test_parse_markdown_structure(client, auth_headers):
    """验证 Markdown 标题、分组、日期和人天能解析成草稿。"""
    response = _upload(client, auth_headers, SAMPLE_MD.encode("utf-8"), "问题记录.md")
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["file_type"] == "md"
    # 「统计工时」区块里的列表和代码块不算条目
    assert body["entry_count"] == 3
    entries = body["entries"]

    first = entries[0]
    assert first["title"] == "组件增加电子原文校验并记录失败原文的日志信息"
    # 原文只有标题和元信息时，描述留空，避免标题与内容重复
    assert first["description"] is None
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
    """验证 Markdown 标题取语义摘要而不是简单截断。"""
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
    entries = response.json()["entries"]
    titles = [entry["title"] for entry in entries]

    assert titles == [
        "修改档案利用方式的中文名称",
        (
            "在普通用户发起借阅申请单时，以及档案管理员将文件目录挂接到无文件目录借阅申请单中时，"
            "系统自动进行借阅密级检测"
        ),
    ]
    assert all(len(title) <= 60 for title in titles)
    assert entries[0]["description"].startswith("（系统所有位置")
    assert not entries[0]["description"].startswith(entries[0]["title"])


def test_description_drops_clauses_already_summarized_by_title(client, auth_headers):
    """验证正文会去掉已被标题概括的从句。"""
    content = (
        "## 2026-10-15 周四\n\n"
        "- [ ] 【利用管理】的案卷选项卡和数据定向发布的案卷窗口，有时会出现不稳定的情况，"
        "只显示发布状态列或定向发布状态列，需排查问题并修复。\n"
    )
    response = _upload(client, auth_headers, content.encode("utf-8"), "重复描述.md")
    assert response.status_code == 200, response.text
    entry = response.json()["entries"][0]

    assert entry["title"] == (
        "【利用管理】的案卷选项卡和数据定向发布的案卷窗口，只显示发布状态列或定向发布状态列，需排查问题并修复"
    )
    assert entry["description"] == "有时会出现不稳定的情况。"


def test_description_omits_number_when_only_title_remains():
    """验证正文只剩标题时不再保留序号。"""
    from app.services.library.parsing.md import make_description

    title = "产品结构树归档，6004影响结构树存在相同节点时xml的接收"
    assert make_description(f"1.{title}（1天）", title) is None


def test_description_does_not_start_with_leftover_punctuation():
    """验证正文清理后不会以残留标点开头。"""
    from app.services.library.parsing.md import make_description

    title = "档案数据模块信息包上传时要调用四性检测，失败的跳过并记录原因"
    raw = "5.档案数据模块信息包上传时要调用四性检测，成功的方可进行接收，失败的跳过并记录原因。"
    assert make_description(raw, title) == "成功的方可进行接收。"


def test_markdown_image_is_kept_as_visible_placeholder(client, auth_headers):
    """验证 Markdown 图片会保留为可见占位标记。"""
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
    """验证解析接口会拒绝旧版和不支持的格式。"""
    legacy = _upload(client, auth_headers, b"\xd0\xcf\x11\xe0", "接口规范.doc")
    assert legacy.status_code == 400
    assert "docx" in legacy.json()["detail"]

    unknown = _upload(client, auth_headers, b"binary", "安装包.zip")
    assert unknown.status_code == 400


def test_parse_docx(client, auth_headers):
    """验证 Word 段落、枚举和分组能解析成草稿。"""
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
    assert style_entry["description"].startswith("①")
    assert "①" in style_entry["description"]
    assert "②" in style_entry["description"]
    assert "默认使用人说明" in style_entry["description"]
    home_entry = next(entry for entry in body["entries"] if entry["title"] == "修改院本部档案系统首页表述")
    assert home_entry["description"] is None


def test_docx_images_are_committed_as_attachments(client, auth_headers, tmp_path, monkeypatch):
    """验证 Word 内嵌图片会在入库时写成附件。"""
    from docx import Document
    from docx.shared import Inches

    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    document = Document()
    document.add_paragraph("修改登录页报错提示文案并补充截图")
    image_paragraph = document.add_paragraph()
    image_paragraph.add_run().add_picture(io.BytesIO(TINY_PNG), width=Inches(0.2))
    buffer = io.BytesIO()
    document.save(buffer)

    parsed = _upload(client, auth_headers, buffer.getvalue(), "带图片.docx").json()
    assert parsed["import_id"]
    assert parsed["entries"][0]["images"][0]["content_type"] == "image/png"
    image_key = parsed["entries"][0]["images"][0]["key"]

    commit = _commit(
        client,
        auth_headers,
        {
            "import_id": parsed["import_id"],
            "entries": [
                {
                    "title": parsed["entries"][0]["title"],
                    "description": parsed["entries"][0]["description"],
                    "raw_text": parsed["entries"][0]["raw_text"],
                    # 重复 key 只能落一份附件，避免客户端重复提交造成重复入库
                    "image_keys": [image_key, image_key],
                }
            ],
        },
    )
    assert commit.status_code == 200, commit.text
    assert commit.json()["attachments"] == 1

    item = client.get(f"/api/v1/ledger/items/{commit.json()['items'][0]['id']}", headers=auth_headers).json()
    assert item["attachments"][0]["filename"].endswith(".png")
    download = client.get(
        f"/api/v1/ledger/attachments/{item['attachments'][0]['id']}/download",
        headers=auth_headers,
    )
    assert download.status_code == 200
    assert download.content == TINY_PNG
    from app.core.storage import get_storage, import_batch_prefix

    assert not get_storage().exists(f"{import_batch_prefix(parsed['import_id'])}/manifest.json")


def test_auto_uses_semantic_model_for_flexible_docx(client, auth_headers, tmp_path, monkeypatch):
    """验证自动模式会用语义模型处理排版灵活的 Word。"""
    from docx import Document
    from docx.shared import Inches

    from app.core.config import settings
    from app.services.library.parsing import llm

    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    _enable_llm(client)
    prompts: list[str] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        prompts.append(user)
        return {
            "entries": [
                {
                    "title": "登录失败时展示可读提示并保留错误码",
                    "description": "截图用于说明当前错误提示位置",
                    "raw_text": "登录页报错时界面没有说明。（2天）\n[[TRACEHUB_IMAGE_1]]",
                    "type": "issue",
                    "status": "pending",
                }
            ]
        }

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    document = Document()
    paragraph = document.add_paragraph("登录页报错时界面没有说明。（2天）")
    paragraph.add_run().add_picture(io.BytesIO(TINY_PNG), width=Inches(0.2))
    buffer = io.BytesIO()
    document.save(buffer)

    parsed = _upload(client, auth_headers, buffer.getvalue(), "不同版式.docx").json()

    assert parsed["source"] == "llm"
    assert parsed["entry_count"] == 1
    assert parsed["entries"][0]["title"] == "登录失败时展示可读提示并保留错误码"
    assert parsed["entries"][0]["description"] == "截图用于说明当前错误提示位置"
    assert parsed["entries"][0]["days"] == 2.0
    assert "[[TRACEHUB_IMAGE_1]]" in prompts[0]
    assert "规则预扫描线索" in prompts[0]
    assert '"人天": 2.0' in prompts[0]
    assert "[[TRACEHUB_IMAGE_" not in parsed["entries"][0]["raw_text"]
    assert "[图片：" in parsed["entries"][0]["raw_text"]
    assert parsed["import_id"]

    commit = _commit(
        client,
        auth_headers,
        {
            "import_id": parsed["import_id"],
            "entries": [
                {
                    "title": parsed["entries"][0]["title"],
                    "description": parsed["entries"][0]["description"],
                    "raw_text": parsed["entries"][0]["raw_text"],
                    "image_keys": [parsed["entries"][0]["images"][0]["key"]],
                }
            ],
        },
    )
    assert commit.status_code == 200, commit.text
    assert commit.json()["attachments"] == 1


def test_long_docx_uses_chunks_after_exceeding_single_request_limit(
    client,
    auth_headers,
    tmp_path,
    monkeypatch,
):
    """验证超长 Word 在超过单次上限后改用分块解析。"""
    from docx import Document

    from app.core.config import settings
    from app.services.library.parsing import llm

    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    _enable_llm(client)
    prompts: list[str] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        prompts.append(user)
        document_text = user.split("文档内容：\n", 1)[1]
        return {
            "entries": [
                {
                    "title": block[:40],
                    "description": None,
                    "raw_text": block,
                    "type": "requirement",
                    "status": "pending",
                }
                for block in document_text.split("\n\n")
                if block.strip()
            ]
        }

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    document = Document()
    document.add_paragraph(f"新增需求甲：{'甲' * 8_000}。【1天】")
    document.add_paragraph(f"新增需求乙：{'乙' * 8_000}。【2天】")
    document.add_paragraph(f"新增需求丙：{'丙' * 8_000}。【3天】")
    buffer = io.BytesIO()
    document.save(buffer)

    body = _upload(client, auth_headers, buffer.getvalue(), "长需求.docx").json()

    assert body["source"] == "llm"
    assert body["entry_count"] == 3
    assert [entry["estimated_days"] for entry in body["entries"]] == [1.0, 2.0, 3.0]
    assert 2 <= len(prompts) <= llm.MAX_CHUNKS_PER_DOCUMENT
    for prompt in prompts:
        document_text = prompt.split("文档内容：\n", 1)[1]
        assert "当前片段：整篇文档" not in prompt
        assert len(document_text) <= llm.SINGLE_REQUEST_MAX_CHARS
    for index, prompt in enumerate(prompts, start=1):
        for other in range(1, 4):
            expected = f'"人天": {float(other)}'
            assert (expected in prompt) is (other == index)


def test_document_chunks_split_an_oversized_single_paragraph():
    """验证单个超长段落也会被切分成可处理的块。"""
    from app.services.library.parsing import llm

    text = "长" * (llm.CHUNK_SIZE * 2 + 10)
    chunks = llm._chunks(text)

    assert len(chunks) == 3
    assert all(len(chunk) <= llm.CHUNK_SIZE for chunk in chunks)
    assert "".join(chunks) == text


def test_fallback_chunks_stay_within_single_minute_request_budget():
    """验证回退分块控制在单分钟请求预算内。"""
    from app.services.library.parsing import llm

    text = "\n\n".join(f"第 {index} 条：{'内容' * 240}" for index in range(13))
    chunks = llm._fallback_chunks(text)

    assert 1 <= len(chunks) <= llm.MAX_CHUNKS_PER_DOCUMENT
    assert "".join("".join(chunks).split()) == "".join(text.split())


def test_normal_document_uses_one_model_request(monkeypatch):
    """验证普通长度文档只调用一次模型。"""
    from app.services.library.parsing import llm

    monkeypatch.setattr(llm, "is_available", lambda db=None: True)
    calls: list[dict] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        calls.append({"user": user, **kwargs})
        return {
            "entries": [
                {
                    "title": "一次请求解析完整文档",
                    "description": "保留关键事实。",
                    "raw_text": user.split("文档内容：\n", 1)[1],
                }
            ]
        }

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    text = "第一件事需要处理。\n\n第二件事也要处理。"
    entries, warnings = llm.structure_text(text, expected_entries=2)

    assert len(calls) == 1
    assert "当前片段：整篇文档" in calls[0]["user"]
    assert calls[0]["max_tokens"] >= 2048
    assert calls[0]["min_interval_seconds"] == llm.DOCUMENT_REQUEST_INTERVAL_SECONDS
    assert calls[0]["rate_limit_retries"] == 1
    assert entries[0]["title"] == "一次请求解析完整文档"
    assert warnings == []


def test_single_request_failure_retries_with_large_chunks(monkeypatch):
    """验证单次调用失败后会用较大分块重试。"""
    from app.services.library.parsing import llm

    monkeypatch.setattr(llm, "is_available", lambda db=None: True)
    prompts: list[str] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        prompts.append(user)
        if "当前片段：整篇文档" in user:
            return None
        block = user.split("文档内容：\n", 1)[1]
        return {
            "entries": [
                {
                    "title": block[:20],
                    "description": "分块重试成功。",
                    "raw_text": block,
                }
            ]
        }

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    text = f"{'甲' * 500}\n\n{'乙' * 500}"
    entries, warnings = llm.structure_text(text, expected_entries=2)

    assert "当前片段：整篇文档" in prompts[0]
    assert len(prompts) == 3
    assert all("当前片段：" in prompt for prompt in prompts[1:])
    assert len(entries) == 2
    assert warnings == []


def test_many_expected_entries_skip_single_request(monkeypatch):
    """验证预期条目很多时跳过单次整文请求。"""
    from app.services.library.parsing import llm

    monkeypatch.setattr(llm, "is_available", lambda db=None: True)
    prompts: list[str] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        prompts.append(user)
        return {"entries": [{"title": "分块结果", "raw_text": "原文"}]}

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    entries, _ = llm.structure_text(
        "条目很多但原文并不长。",
        expected_entries=llm.SINGLE_REQUEST_MAX_ENTRIES + 1,
    )

    assert len(prompts) == 1
    assert "当前片段：整篇文档" not in prompts[0]
    assert "当前片段：1/1" in prompts[0]
    assert entries[0]["title"] == "分块结果"


def test_chunk_failures_are_not_exposed_as_user_warnings(monkeypatch):
    """验证分块失败不会把技术细节暴露给用户。"""
    from app.services.library.parsing import llm

    monkeypatch.setattr(llm, "is_available", lambda db=None: True)
    monkeypatch.setattr(llm, "chat_json", lambda *args, **kwargs: None)

    entries, warnings = llm.structure_text("第一段\n\n第二段")

    assert entries == []
    assert warnings == []


def test_full_model_failure_falls_back_to_rules_without_technical_warning(
    client,
    auth_headers,
    monkeypatch,
):
    """验证模型完全失败时回退规则且不提示技术错误。"""
    from app.services.library.parsing import llm

    _enable_llm(client)
    monkeypatch.setattr(llm, "chat_json", lambda *args, **kwargs: None)

    content = "## 2026-10-15 周四\n\n- [x] 模型失败时保留这条记录"
    response = _upload(client, auth_headers, content.encode(), "整段失败.md", mode="auto")

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "rule"
    assert body["entry_count"] == 1
    assert body["entries"][0]["raw_text"] == "- [x] 模型失败时保留这条记录"
    assert not any("调用大模型失败" in warning for warning in body["warnings"])


def test_partial_model_failure_falls_back_to_rules_without_user_warning(
    client,
    auth_headers,
    monkeypatch,
):
    """验证模型部分失败时按规则回退且不提示技术错误。"""
    from app.services.library.parsing import llm

    _enable_llm(client)

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        if "当前片段：1/2" not in user:
            return None
        block = user.split("文档内容：\n", 1)[1]
        return {
            "entries": [
                {
                    "title": "第一段由模型整理",
                    "description": "第一段整理后的记录内容。",
                    "raw_text": block,
                }
            ]
        }

    monkeypatch.setattr(llm, "chat_json", fake_chat_json)
    first = f"## 2026-10-15 周四\n\n- [x] 第一段：{'甲' * 300}"
    second = f"## 2026-10-16 周五\n\n- [x] 第二段：{'乙' * 300}"

    response = _upload(
        client,
        auth_headers,
        f"{first}\n\n{second}".encode(),
        "分段导入.md",
        mode="auto",
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "llm"
    assert body["entry_count"] == 2
    assert any(entry["title"] == "第一段由模型整理" for entry in body["entries"])
    assert any("第二段" in (entry["raw_text"] or "") for entry in body["entries"])
    assert not any("调用大模型失败" in warning for warning in body["warnings"])


def test_markdown_data_uri_images_are_imported(client, auth_headers, tmp_path, monkeypatch):
    """验证 Markdown data URI 图片会随草稿导入。"""
    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    encoded = base64.b64encode(TINY_PNG).decode()
    content = f"""## 2026-10-15 周四

- [ ] 归档审核，数据移动，详细需求见截图

  ![归档审核截图](data:image/png;base64,{encoded})
"""
    body = _upload(client, auth_headers, content.encode("utf-8"), "内嵌图片.md").json()

    assert body["import_id"]
    assert len(body["entries"][0]["images"]) == 1
    assert body["entries"][0]["images"][0]["content_type"] == "image/png"
    assert body["entries"][0]["description"].endswith("[图片：归档审核截图]")
    assert not body["warnings"]


def test_parse_xlsx(client, auth_headers):
    """验证带标准表头的 Excel 能按行解析成人天草稿。"""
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
    assert second["description"] == "关联逻辑开发（年度+凭证号）"
    assert second["description"] != second["title"]


def test_xlsx_without_details_does_not_repeat_title(client, auth_headers):
    """验证 Excel 没有明细时正文不会重复标题。"""
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["工作内容", "工作量（人天）"])
    sheet.append(["只写了工作内容", 1])
    buffer = io.BytesIO()
    workbook.save(buffer)

    body = _upload(client, auth_headers, buffer.getvalue(), "简表.xlsx").json()
    assert body["entry_count"] == 1
    assert body["entries"][0]["title"] == "只写了工作内容"
    assert body["entries"][0]["description"] is None


def test_xlsx_embedded_image_is_mapped_to_its_row(client, auth_headers, tmp_path, monkeypatch):
    """验证 Excel 内嵌图片会归属到所在行。"""
    from openpyxl import Workbook

    from app.core.config import settings

    monkeypatch.setattr(settings, "storage_dir", tmp_path / "uploads")
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(["工作内容", "子模块", "工作量（人天）"])
    sheet.append(["财务模块增加截图", "上传凭证时需要保留截图", 1])
    original = io.BytesIO()
    workbook.save(original)

    with zipfile.ZipFile(io.BytesIO(original.getvalue())) as source_zip:
        files = {name: source_zip.read(name) for name in source_zip.namelist()}
    files["xl/media/image1.png"] = TINY_PNG
    files["xl/drawings/drawing1.xml"] = b"""<?xml version="1.0" encoding="UTF-8"?>
<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
 xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
 <xdr:twoCellAnchor>
  <xdr:from><xdr:col>1</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>1</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>
  <xdr:to><xdr:col>2</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>2</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>
  <xdr:pic>
   <xdr:nvPicPr><xdr:cNvPr id="1" name="Picture 1"/><xdr:cNvPicPr/></xdr:nvPicPr>
   <xdr:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill>
   <xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="100" cy="100"/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr>
  </xdr:pic>
  <xdr:clientData/>
 </xdr:twoCellAnchor>
</xdr:wsDr>"""
    files["xl/drawings/_rels/drawing1.xml.rels"] = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
  Target="../media/image1.png"/>
</Relationships>"""
    files["xl/worksheets/_rels/sheet1.xml.rels"] = b"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rIdDrawing" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing"
  Target="../drawings/drawing1.xml"/>
</Relationships>"""
    files["xl/worksheets/sheet1.xml"] = files["xl/worksheets/sheet1.xml"].replace(
        b"</worksheet>",
        b'<drawing xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        b'r:id="rIdDrawing"/></worksheet>',
    )
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w", compression=zipfile.ZIP_DEFLATED) as target_zip:
        for name, content in files.items():
            target_zip.writestr(name, content)

    body = _upload(client, auth_headers, result.getvalue(), "带图片.xlsx").json()
    assert body["entry_count"] == 1
    assert len(body["entries"][0]["images"]) == 1
    assert body["entries"][0]["images"][0]["content_type"] == "image/png"


def test_commit_creates_items_and_worklogs(client, auth_headers, project):
    """验证确认导入会创建记录并按人天生成报工。"""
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
    response = _commit(client, auth_headers, payload)
    assert response.status_code == 200, response.text
    body = response.json()

    assert body["created"] == 2
    assert body["worklogs"] == 1

    first = body["items"][0]
    detail = client.get(f"/api/v1/ledger/items/{first['id']}", headers=auth_headers).json()
    assert detail["estimated_days"] == 2.0
    assert detail["actual_days"] == 2.0
    assert detail["project_id"] == project.id
    # 文档里的日期回填成创建时间，而不是导入当天
    assert detail["created_at"].startswith("2025-03-25")
    assert detail["completed_at"].startswith("2025-03-26")

    ledger = client.get("/api/v1/ledger/items", params={"keyword": "回收站加清空按钮"}, headers=auth_headers).json()
    assert ledger["total"] == 1


def test_commit_keeps_content_and_raw_text_separate(client, auth_headers):
    """验证入库时正文与原文分别保存。"""
    raw_text = "- [x] 3、修复归档接口日志输出\n- 保留完整原文，不做摘要"
    response = _commit(
        client,
        auth_headers,
        {
            "entries": [
                {
                    "title": "修复归档接口日志输出",
                    "description": "日志输出问题",
                    "raw_text": raw_text,
                }
            ]
        },
    )
    assert response.status_code == 200, response.text

    item_id = response.json()["items"][0]["id"]
    detail = client.get(f"/api/v1/ledger/items/{item_id}", headers=auth_headers).json()
    assert detail["description"] == "日志输出问题"
    assert detail["raw_text"] == raw_text


def test_parse_then_commit_roundtrip(client, auth_headers):
    """验证解析到确认入库的完整往返流程。"""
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
    response = _commit(client, auth_headers, {"entries": entries})
    assert response.status_code == 200, response.text
    assert response.json()["created"] == 3
    assert response.json()["worklogs"] == 3


# 没有固定格式的一段文字：规则切不出条目，正好用来验大模型兜底那条路
MESSY_TEXT = """这周的会开完了，几个事记一下。

财务那边说角色权限不对，财务人员看不到档案数据模块，要放开，张姐说给一天。

还有凭证和回单、发票的关联查询，要支持跨年度，工作量评估给了六个人天，已经做完了，7月18号完成的。
"""


def test_ai_fallback_when_rules_find_nothing(client, auth_headers, monkeypatch):
    """验证规则解析不到内容时会尝试 AI 解析。"""
    from app.services.library.parsing import llm

    _enable_llm(client)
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
    assert first["description"] == "财务人员角色需要能查看档案数据模块"
    assert first["warning"]

    second = body["entries"][1]
    assert second["status"] == "done"
    assert second["completed_on"] == "2026-07-18"
    assert second["estimated_days"] == 6.0


def test_llm_description_is_not_rewritten_by_rule_cleanup(client, auth_headers, monkeypatch):
    """验证模型整理过的正文不会被规则二次改写。"""
    from app.services.library.parsing import llm

    description = "归档时间，改在和归档人一块写。字段显示在归档人姓名旁边，保存后同步更新时间。"
    _enable_llm(client)
    monkeypatch.setattr(
        llm,
        "chat_json",
        lambda system, user, **kwargs: {
            "entries": [
                {
                    "title": "归档时间改在归档人一块写",
                    "type": "requirement",
                    "description": description,
                    "raw_text": "归档时间，改在和归档人一块写。字段显示在归档人姓名旁边，保存后同步更新时间。",
                }
            ]
        },
    )

    response = _upload(client, auth_headers, MESSY_TEXT.encode("utf-8"), "会议纪要.txt")
    assert response.status_code == 200, response.text
    assert response.json()["entries"][0]["description"] == description


def test_rule_mode_never_calls_the_model(client, auth_headers, monkeypatch):
    """验证规则模式不会调用模型。"""
    from app.services.library.parsing import llm

    _enable_llm(client)

    def _explode(system, user):
        """一旦被调用就断言规则模式误用了模型。"""
        raise AssertionError("mode=rule 时不应该调用大模型")

    monkeypatch.setattr(llm, "chat_json", _explode)

    response = _upload(client, auth_headers, MESSY_TEXT.encode("utf-8"), "会议纪要.txt", mode="rule")
    assert response.status_code == 200, response.text
    assert response.json()["entry_count"] == 0
    assert response.json()["source"] == "rule"


def test_auto_structured_markdown_uses_the_model_when_available(client, auth_headers, monkeypatch):
    """验证自动模式在模型可用时优先语义解析 Markdown。"""
    from app.services.library.parsing import llm

    prompts: list[str] = []

    def fake_chat_json(system, user, **kwargs):
        """伪造模型返回结构化 JSON 的响应。"""
        prompts.append(user)
        return {
            "entries": [
                {
                    "title": "记录导入失败的数据并提供下载",
                    "description": "记录导入失败的数据，并提供可下载的错误清单。",
                    "raw_text": "- [x] 记录导入失败的数据并提供下载",
                }
            ]
        }

    _enable_llm(client)
    monkeypatch.setattr(llm, "chat_json", fake_chat_json)

    content = "## 2026-10-15 周四\n\n- [x] 记录导入失败的数据并提供下载\n"
    response = _upload(client, auth_headers, content.encode("utf-8"), "问题记录.md", mode="auto")
    assert response.status_code == 200, response.text
    body = response.json()
    assert prompts
    assert body["source"] == "llm"
    assert body["entries"][0]["description"] == "记录导入失败的数据，并提供可下载的错误清单。"


def test_without_model_key_it_still_works(client, auth_headers):
    """没配大模型时，干净格式照常解析，只是拿不到兜底。"""
    body = _upload(client, auth_headers, SAMPLE_MD.encode("utf-8"), "问题记录.md").json()
    assert body["source"] == "rule"
    assert body["llm_available"] is False
    assert body["entry_count"] == 3
