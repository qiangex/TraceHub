"""大模型接入。

只依赖 OpenAI 兼容的 /chat/completions 接口，因此 OpenAI、通义、DeepSeek、
Ollama、vLLM 等都可以通过改 AI_BASE_URL 接入，不需要改业务代码。
"""

import json
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def llm_available() -> bool:
    return settings.ai_enabled


def chat(messages: list[dict[str, str]], temperature: float = 0.2) -> str | None:
    """调用对话接口，返回文本内容；未配置或失败返回 None。"""
    if not llm_available():
        return None

    url = f"{settings.ai_base_url.rstrip('/')}/chat/completions"
    payload: dict[str, Any] = {
        "model": settings.ai_model,
        "messages": messages,
        "temperature": temperature,
    }
    headers = {
        "Authorization": f"Bearer {settings.ai_api_key}",
        "Content-Type": "application/json",
    }

    try:
        with httpx.Client(timeout=settings.ai_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError:
        logger.warning("调用大模型失败", exc_info=True)
        return None

    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        logger.warning("大模型响应结构异常: %s", str(data)[:300])
        return None


def chat_json(system_prompt: str, user_prompt: str) -> dict | None:
    """要求模型输出 JSON 并解析。解析失败返回 None。"""
    content = chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
    )
    if not content:
        return None

    text = content.strip()
    # 兼容 ```json ... ``` 包裹
    if text.startswith("```"):
        parts = text.split("```")
        text = parts[1] if len(parts) > 1 else text
        text = text.removeprefix("json").strip()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("大模型返回的不是合法 JSON: %s", text[:300])
        return None
    return parsed if isinstance(parsed, dict) else None
