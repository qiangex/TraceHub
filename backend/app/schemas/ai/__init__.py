"""AI 接口模型。"""

from app.schemas.ai.ask import AiAskAnswerOut, AiAskRequest
from app.schemas.ai.call_log import (
    AiCallLogDetail,
    AiCallLogOption,
    AiCallLogOptions,
    AiCallLogOut,
    AiCallLogSummary,
    AiCallType,
)
from app.schemas.ai.ingest import AiParseRequest, AiParseResultOut, AiSimilarHit
from app.schemas.ai.provider import (
    AiProviderCreate,
    AiProviderModelsOut,
    AiProviderOut,
    AiProviderRole,
    AiProviderType,
    AiProviderUpdate,
)
from app.schemas.ai.report import AiReportStats, AiSummarizeOut, AiWeeklyReportOut
from app.schemas.ai.setting import AiSettingOut, AiSettingUpdate

__all__ = [
    "AiAskAnswerOut",
    "AiAskRequest",
    "AiCallLogDetail",
    "AiCallLogOption",
    "AiCallLogOptions",
    "AiCallLogOut",
    "AiCallLogSummary",
    "AiParseRequest",
    "AiParseResultOut",
    "AiProviderCreate",
    "AiProviderModelsOut",
    "AiProviderOut",
    "AiProviderUpdate",
    "AiReportStats",
    "AiSettingOut",
    "AiSettingUpdate",
    "AiSimilarHit",
    "AiSummarizeOut",
    "AiWeeklyReportOut",
    "AiCallType",
    "AiProviderRole",
    "AiProviderType",
]
