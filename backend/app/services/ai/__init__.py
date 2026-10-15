"""AI 能力：自然语言解析、查重、摘要、周报。

所有能力都设计成"有模型更好，没模型也能用"，避免系统依赖外部服务才能启动。
"""

from app.services.ai.parser import build_draft, parse_text
from app.services.ai.provider import chat_json, llm_available
from app.services.ai.reports import summarize_item, weekly_report

__all__ = [
    "build_draft",
    "chat_json",
    "llm_available",
    "parse_text",
    "summarize_item",
    "weekly_report",
]
