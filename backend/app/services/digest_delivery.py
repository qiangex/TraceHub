"""摘要外送：把周报 Markdown 或结构化报表推送到外部 Webhook。

只负责"送出去"，不负责生成：报表口径仍在 `services.ai.reports.weekly_report`。
推送是尽力而为的，失败只返回错误信息，不影响本地报表落盘。
"""

from __future__ import annotations

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_FORMATS = {"markdown", "json"}


def build_payload(report: dict, markdown: str, output_format: str) -> dict:
    """按目标渠道组装请求体；格式不合法时直接报错，避免悄悄按错误格式发出去。"""
    if output_format not in SUPPORTED_FORMATS:
        raise ValueError(f"不支持的摘要推送格式：{output_format}")
    if output_format == "json":
        return {"format": "json", "report": report, "text": markdown}
    return {"format": "markdown", "text": markdown}


def deliver(report: dict, markdown: str, output_format: str | None = None) -> tuple[bool, str | None]:
    """推送摘要，返回 (是否成功, 失败原因)。

    未配置 `DIGEST_WEBHOOK_URL` 时返回 False 和明确提示，由调用方决定是否算失败。
    """
    url = settings.digest_webhook_url.strip()
    if not url:
        return False, "未配置 DIGEST_WEBHOOK_URL"

    target_format = (output_format or settings.digest_webhook_format or "markdown").strip().lower()
    try:
        payload = build_payload(report, markdown, target_format)
    except ValueError as exc:
        return False, str(exc)

    headers = {"Content-Type": "application/json"}
    if settings.digest_webhook_token:
        headers["X-TraceHub-Token"] = settings.digest_webhook_token

    try:
        response = httpx.post(
            url,
            json=payload,
            headers=headers,
            timeout=settings.digest_webhook_timeout_seconds,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning("摘要推送失败：%s", exc)
        return False, str(exc)

    logger.info("摘要已推送（%s）", target_format)
    return True, None
