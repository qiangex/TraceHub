"""大模型接入兼容层。

业务模块只认这里的三个函数；具体服务选择、备用切换、用量与错误审计在 gateway 中完成。
"""

import json
import logging

from sqlalchemy.orm import Session

from app.services.ai.gateway import gateway_chat, has_available_model

logger = logging.getLogger(__name__)


def llm_available(db: Session | None = None) -> bool:
    """数据库配置或环境变量至少有一个可用模型时为真。"""
    return has_available_model(db)


def chat(
    messages: list[dict[str, str]],
    temperature: float = 0.2,
    *,
    db: Session | None = None,
    scene: str = "general",
    user_id: int | None = None,
    call_type: str = "business",
    max_tokens: int | None = None,
    min_interval_seconds: float = 0.0,
    rate_limit_retries: int = 0,
) -> str | None:
    """调用对话接口，返回文本内容；未配置或失败返回 None。"""
    return gateway_chat(
        messages,
        temperature,
        db=db,
        scene=scene,
        user_id=user_id,
        call_type=call_type,
        max_tokens=max_tokens,
        min_interval_seconds=min_interval_seconds,
        rate_limit_retries=rate_limit_retries,
    )


def _parse_json_content(content: str) -> dict:
    """从模型回复中取 JSON，兼容 Markdown 代码块包裹。"""
    text = content.strip()
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        text = text.removeprefix("json").strip()

    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("模型返回的 JSON 不是对象")
    return parsed


def chat_json(
    system_prompt: str,
    user_prompt: str,
    *,
    db: Session | None = None,
    scene: str = "json",
    user_id: int | None = None,
    call_type: str = "business",
    max_tokens: int | None = None,
    min_interval_seconds: float = 0.0,
    rate_limit_retries: int = 0,
) -> dict | None:
    """要求模型输出 JSON 并解析。解析失败返回 None。"""
    return gateway_chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        db=db,
        scene=scene,
        user_id=user_id,
        call_type=call_type,
        max_tokens=max_tokens,
        min_interval_seconds=min_interval_seconds,
        rate_limit_retries=rate_limit_retries,
        response_parser=_parse_json_content,
    )
