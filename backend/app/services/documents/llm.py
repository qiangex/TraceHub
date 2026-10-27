"""文档结构化的大模型兜底。

规则解析只擅长「有格式」的文档。现实里的需求文档更多是散落的段落、会议纪要、
聊天记录粘贴出来的文本 —— 那种东西没有固定结构可依，只能让大模型先切段、再归一化。

约定和现有 AI 能力保持一致：
- **只依据原文**，不允许补充原文里没有的项目名、人名、日期
- 没配置模型时返回 None，上层自动退回归档规则，功能不因此不可用
- 结构化结果同样只出草稿，入库前必须人工确认
"""

import logging

from app.services.ai.prompt import CHUNK_CHARS, join_names
from app.services.ai.provider import chat_json, llm_available

logger = logging.getLogger(__name__)

# 一次喂给模型的文本上限，超了就按段落切块分别结构化（预算统一在 ai.prompt）
CHUNK_SIZE = CHUNK_CHARS
# 单份文档最多产出多少条，防止一份巨长的文档写爆台账
MAX_ENTRIES = 200

SYSTEM_PROMPT = """你在把「需求 / 整改问题」类文档拆成台账条目，供人工确认后入库。

硬性要求：
1. 只用原文里出现的信息，绝对不要编造项目名、人名、日期、工作量。
2. 原文里明确写了的事项才拆成条目；纯目录、章节标题、客套话不要拆。
3. 一条只讲一件事；同一件事的多段描述合并成一条。

只输出 JSON，形如：
{"entries": [
  {
    "title": "一句话说清是什么，不超过 60 字",
    "type": "requirement | issue | followup",
    "description": "原文中这件事的完整描述，保留细节",
    "days": 人天数字或 null,
    "due_date": "YYYY-MM-DD 或 null",
    "occurred_on": "提出日期 YYYY-MM-DD 或 null",
    "completed_on": "完成日期 YYYY-MM-DD 或 null",
    "source": "提出人和来源，如 提出人：张三（微信）；原文没写就 null",
    "status": "pending | in_progress | done | on_hold | wont_do",
    "group": "所属章节或日期分组标题，没有就 null"
  }
]}

判定口径：明显是"要做什么"归 requirement，"哪里不对要改"归 issue，
还没定论只是先记下来的归 followup。原文写明已完成就填 done。
"""


def available(db=None) -> bool:
    return llm_available(db)


def _chunks(text: str, size: int = CHUNK_SIZE) -> list[str]:
    """按空行分段再拼块，尽量不把一件事切两半。"""
    blocks = [block.strip() for block in text.split("\n\n")]
    chunks: list[str] = []
    buffer = ""
    for block in blocks:
        if not block:
            continue
        if len(buffer) + len(block) + 2 > size and buffer:
            chunks.append(buffer)
            buffer = block
        else:
            buffer = f"{buffer}\n\n{block}" if buffer else block
    if buffer:
        chunks.append(buffer)
    return chunks


def structure_text(
    text: str,
    *,
    projects: list[str] | None = None,
    users: list[str] | None = None,
    tags: list[str] | None = None,
    filename: str = "",
    db=None,
    user_id: int | None = None,
) -> tuple[list[dict], list[str]]:
    """把一段自由文本结构化。返回 (条目字典列表, 提示)。

    没配模型、调用失败、模型不返回合法 JSON 时都返回空列表，
    由调用方决定退回规则解析 —— 这里的失败不该让整个导入不可用。
    """
    if not available(db):
        return [], ["未配置大模型（AI_PROVIDER / AI_API_KEY），本次只用内置规则解析。"]

    context_lines = []
    if projects:
        context_lines.append(f"系统里已有的项目名：{join_names(projects)}")
    if users:
        context_lines.append(f"系统里已有的人员：{join_names(users)}")
    if tags:
        context_lines.append(f"系统里已有的标签：{join_names(tags)}")
    context_lines.append("（这些只是帮助对齐名称，原文里没出现就不要用）")
    context = "\n".join(context_lines)

    entries: list[dict] = []
    warnings: list[str] = []
    for index, chunk in enumerate(_chunks(text), start=1):
        prompt = f"{context}\n\n文件名：{filename}\n\n文档内容：\n{chunk}"
        parsed = chat_json(
            SYSTEM_PROMPT,
            prompt,
            db=db,
            scene="document.structure",
            user_id=user_id,
        )
        if not parsed:
            warnings.append(f"第 {index} 段调用大模型失败，这段退回规则解析。")
            continue
        chunk_entries = parsed.get("entries")
        if isinstance(chunk_entries, list):
            entries.extend(entry for entry in chunk_entries if isinstance(entry, dict))

    if not entries:
        warnings.append("大模型没有返回可用的条目，已退回规则解析。")
    if len(entries) > MAX_ENTRIES:
        entries = entries[:MAX_ENTRIES]
        warnings.append(f"条目超过 {MAX_ENTRIES} 条，已截断，请分批导入。")
    return entries, warnings
