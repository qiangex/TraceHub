"""AI 模型调用记录查询与统计。"""

from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, distinct, func, or_, select, update
from sqlalchemy.orm import Session, defer

from app.core.config import settings
from app.db.base import utcnow
from app.models import AiCallLog
from app.schemas.ai.call_log import AiCallLogOption, AiCallLogOptions, AiCallLogSummary


def list_call_logs(
    db: Session,
    *,
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
    page: int,
    page_size: int,
) -> tuple[list[AiCallLog], int]:
    """按条件分页查询模型调用日志。"""
    conditions = _log_conditions(start_at, end_at, provider_id, model, success, call_type, scene)
    rows = list(
        db.execute(
            select(AiCallLog)
            .options(defer(AiCallLog.request_body), defer(AiCallLog.response_body))
            .where(*conditions)
            .order_by(AiCallLog.created_at.desc(), AiCallLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).scalars()
    )
    total = db.execute(select(func.count(AiCallLog.id)).where(*conditions)).scalar_one()
    return rows, total


def get_call_log(db: Session, log_id: int) -> AiCallLog:
    """读取一条调用详情；正文只在详情接口返回，避免列表响应过大。"""
    log = db.get(AiCallLog, log_id)
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="调用记录不存在")
    return log


def summarize_call_logs(
    db: Session,
    *,
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
) -> AiCallLogSummary:
    """汇总模型调用次数、耗时和失败率。"""
    conditions = _log_conditions(start_at, end_at, provider_id, model, success, call_type, scene)
    calls, successes, input_tokens, output_tokens, total_tokens, avg_latency = db.execute(
        select(
            func.count(AiCallLog.id),
            func.coalesce(func.sum(case((AiCallLog.success.is_(True), 1), else_=0)), 0),
            func.coalesce(func.sum(AiCallLog.input_tokens), 0),
            func.coalesce(func.sum(AiCallLog.output_tokens), 0),
            func.coalesce(func.sum(AiCallLog.total_tokens), 0),
            func.coalesce(func.avg(AiCallLog.latency_ms), 0),
        ).where(*conditions)
    ).one()
    fallback_switches = db.execute(
        select(func.count(distinct(AiCallLog.request_id))).where(
            *conditions,
            AiCallLog.attempt > 1,
        )
    ).scalar_one()
    calls = int(calls or 0)
    successes = int(successes or 0)
    return AiCallLogSummary(
        calls=calls,
        successes=successes,
        failures=max(calls - successes, 0),
        success_rate=round(successes / calls * 100, 1) if calls else 0,
        input_tokens=int(input_tokens or 0),
        output_tokens=int(output_tokens or 0),
        total_tokens=int(total_tokens or 0),
        avg_latency_ms=round(float(avg_latency or 0)),
        fallback_switches=int(fallback_switches or 0),
    )


def list_call_log_options(db: Session) -> AiCallLogOptions:
    """返回调用记录的筛选项。"""
    provider_rows = db.execute(
        select(AiCallLog.provider_id, AiCallLog.provider_name)
        .where(AiCallLog.provider_id.is_not(None))
        .distinct()
        .order_by(AiCallLog.provider_name)
    ).all()
    models = list(
        db.execute(
            select(AiCallLog.requested_model)
            .where(AiCallLog.requested_model != "")
            .distinct()
            .order_by(AiCallLog.requested_model)
        ).scalars()
    )
    scenes = list(
        db.execute(select(AiCallLog.usage_scene).distinct().order_by(AiCallLog.usage_scene)).scalars()
    )
    return AiCallLogOptions(
        providers=[
            AiCallLogOption(value=int(provider_id), label=provider_name)
            for provider_id, provider_name in provider_rows
            if provider_id is not None
        ],
        models=models,
        scenes=scenes,
    )


def clear_expired_call_log_bodies(db: Session) -> int:
    """清除到期正文并保留审计条目和用量。"""
    cutoff = utcnow() - timedelta(days=settings.ai_log_body_retention_days)
    result = db.execute(
        update(AiCallLog)
        .where(
            AiCallLog.created_at < cutoff,
            or_(AiCallLog.request_body.is_not(None), AiCallLog.response_body.is_not(None)),
        )
        .values(request_body=None, response_body=None)
    )
    db.commit()
    return result.rowcount


def _log_conditions(
    start_at: datetime | None,
    end_at: datetime | None,
    provider_id: int | None,
    model: str | None,
    success: bool | None,
    call_type: str | None,
    scene: str | None,
) -> list:
    """组装调用日志的筛选条件。"""
    conditions = []
    if start_at is not None:
        conditions.append(AiCallLog.created_at >= start_at)
    if end_at is not None:
        conditions.append(AiCallLog.created_at <= end_at)
    if provider_id is not None:
        conditions.append(AiCallLog.provider_id == provider_id)
    if model:
        conditions.append(AiCallLog.requested_model == model.strip())
    if success is not None:
        conditions.append(AiCallLog.success.is_(success))
    if call_type:
        conditions.append(AiCallLog.call_type == call_type)
    if scene:
        conditions.append(AiCallLog.usage_scene == scene.strip())
    return conditions
