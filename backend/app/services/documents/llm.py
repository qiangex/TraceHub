"""文档结构化的大模型兜底。

规则解析只擅长「有格式」的文档。现实里的需求文档更多是散落的段落、会议纪要、
聊天记录粘贴出来的文本 —— 那种东西没有固定结构可依，只能让大模型先切段、再归一化。

约定和现有 AI 能力保持一致：
- **只依据原文**，不允许补充原文里没有的项目名、人名、日期
- 没配置模型时返回 None，上层自动退回归档规则，功能不因此不可用
- 结构化结果同样只出草稿，入库前必须人工确认
"""

import json
import logging
import re
from difflib import SequenceMatcher

from app.services.ai.prompt import join_names
from app.services.ai.provider import chat_json, llm_available

logger = logging.getLogger(__name__)

# 部分兼容模型会按字符截断长 JSON；块太大时仍可能在返回一半时被截断。
CHUNK_SIZE = 600
# 只把与当前片段相关的规则线索拼进 prompt，避免提示词随全文线性膨胀。
MAX_HINTS_PER_CHUNK = 12
# 单份文档最多产出多少条，防止一份巨长的文档写爆台账
MAX_ENTRIES = 200

SYSTEM_PROMPT = """你在把「需求 / 整改问题」类文档拆成台账条目，供人工确认后入库。

硬性要求：
1. 只用原文里出现的信息，绝对不要编造项目名、人名、日期、工作量。
2. 原文里明确写了的事项才拆成条目；纯目录、章节标题、客套话不要拆。
3. 一条只讲一件事；同一件事的多段描述合并成一条。
4. 原文里的 [[TRACEHUB_IMAGE_数字]] 是图片占位，必须原样保留在对应条目的 raw_text 中；
   不要把图片标记写进 title 或 description，也不要移动或删除。

只输出 JSON，形如：
{"entries": [
  {
    "title": "一句话说清是什么，不超过 60 字",
    "type": "requirement | issue | followup",
    "description": "标题之外的补充细节，保留原文事实；原文只有标题这一句则填 null，不要复述标题",
    "raw_text": "原文中对应这条的完整文字，不改写、不扩写",
    "days": 人天数字或 null,
    "due_date": "YYYY-MM-DD 或 null",
    "occurred_on": "提出日期 YYYY-MM-DD 或 null",
    "completed_on": "完成日期 YYYY-MM-DD 或 null",
    "source": "提出人和来源，如 提出人：张三（微信）；原文没写就 null",
    "status": "pending | in_progress | done | on_hold | wont_do",
    "group": "所属章节或日期分组标题，没有就 null"
  }
]}

只输出紧凑 JSON，不要 Markdown 代码块、缩进或空行；值为 null 的字段直接省略。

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
        if len(block) > size:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.extend(_split_oversized_block(block, size))
            continue
        if len(buffer) + len(block) + 2 > size and buffer:
            chunks.append(buffer)
            buffer = block
        else:
            buffer = f"{buffer}\n\n{block}" if buffer else block
    if buffer:
        chunks.append(buffer)
    return chunks


def _split_oversized_block(block: str, size: int) -> list[str]:
    """单个长段落也按句子拆开，避免整段超过模型稳定输出的预算。"""
    parts = [
        part.strip()
        for line in block.splitlines()
        for part in re.split(r"(?<=[。！？；!?;])", line)
        if part.strip()
    ]
    chunks: list[str] = []
    buffer = ""
    for part in parts:
        while len(part) > size:
            if buffer:
                chunks.append(buffer)
                buffer = ""
            chunks.append(part[:size])
            part = part[size:]
        if buffer and len(buffer) + len(part) + 1 > size:
            chunks.append(buffer)
            buffer = part
        else:
            buffer = f"{buffer}\n{part}" if buffer else part
    if buffer:
        chunks.append(buffer)
    return chunks


def _relevant_hint_text(chunk: str, hints: list[dict[str, object]]) -> str:
    """只选与当前片段有原文重合的规则事实；切条仍由模型按语义决定。"""
    relevant = [hint for hint in hints if _hint_overlaps_chunk(hint, chunk)]
    if not relevant:
        return ""
    return json.dumps(relevant[:MAX_HINTS_PER_CHUNK], ensure_ascii=False, indent=2)


def _hint_overlaps_chunk(hint: dict[str, object], chunk: str) -> bool:
    candidate = _overlap_key(str(hint.get("原文片段") or ""))
    probe = _overlap_key(chunk)
    if not candidate or not probe:
        return False
    if candidate in probe or probe in candidate:
        return True
    match = SequenceMatcher(None, candidate, probe, autojunk=False).find_longest_match(
        0,
        len(candidate),
        0,
        len(probe),
    )
    return match.size >= min(24, max(8, len(candidate) // 5))


def _overlap_key(text: str) -> str:
    return re.sub(r"[\s，,、:：；;。.!！?？…—\--]+", "", text).lower()


def structure_text(
    text: str,
    *,
    projects: list[str] | None = None,
    users: list[str] | None = None,
    tags: list[str] | None = None,
    filename: str = "",
    db=None,
    user_id: int | None = None,
    rule_hints: list[dict[str, object]] | None = None,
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
    chunks = _chunks(text)
    for index, chunk in enumerate(chunks, start=1):
        hint_text = _relevant_hint_text(chunk, rule_hints or [])
        hint_block = (
            "\n\n规则预扫描线索（仅在与当前片段相关时校正日期、人天、来源，不得限制语义切条）：\n"
            f"{hint_text}"
            if hint_text
            else ""
        )
        prompt = (
            f"{context}{hint_block}\n\n文件名：{filename}"
            f"\n\n当前片段：{index}/{len(chunks)}\n\n文档内容：\n{chunk}"
        )
        parsed = chat_json(
            SYSTEM_PROMPT,
            prompt,
            db=db,
            scene="document.structure",
            user_id=user_id,
        )
        if not parsed:
            warnings.append(f"第 {index}/{len(chunks)} 段调用大模型失败，这段内容可能未进入草稿，请核对原文。")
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
