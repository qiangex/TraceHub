"""AI 能力相关模型。"""

from datetime import date

from pydantic import BaseModel, Field

from app.models.enums import ItemType, Priority
from app.schemas.code_repository import DevelopmentStats
from app.schemas.item import ItemBrief
from app.schemas.library import LibraryDocumentHit


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000, description="自然语言描述")
    project_id: int | None = Field(default=None, description="限定项目，可提高解析准确度")
    use_llm: bool = Field(default=True, description="是否允许调用大模型，关闭则只用内置规则")


class SimilarHit(BaseModel):
    item: ItemBrief
    score: float


class ParseResultOut(BaseModel):
    """解析草稿。前端可直接填入新建表单，人工确认后再提交。"""

    type: ItemType
    title: str
    description: str | None = None
    due_date: date | None = None
    priority: Priority
    project_id: int | None = None
    project_name: str | None = None
    assignee_id: int | None = None
    assignee_name: str | None = None
    tag_ids: list[int] = Field(default_factory=list)
    tag_names: list[str] = Field(default_factory=list)
    matched: list[str] = Field(default_factory=list, description="命中的解析信号")
    confidence: float = Field(description="解析置信度 0-1")
    source: str = Field(description="rule、llm 或 rule_llm_failed（调了模型但失败、退回规则）")
    similar: list[SimilarHit] = Field(default_factory=list, description="可能重复的已有记录")
    warnings: list[str] = Field(default_factory=list, description="名称对不上等可读提示")


class SummarizeOut(BaseModel):
    summary: str
    source: str
    log_count: int


class ReportStats(BaseModel):
    days: int
    created: int
    completed: int
    open: int
    overdue: int


class WeeklyReportOut(BaseModel):
    text: str
    stats: ReportStats
    sections: dict[str, list[str]]
    source: str
    development: DevelopmentStats | None = None
    sources: list[str] = Field(default_factory=list)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500, description="用一句话提问")
    limit: int = Field(default=10, ge=1, le=50, description="最多返回多少条支撑记录")
    use_llm: bool = Field(default=True, description="是否允许调用大模型润色回答")
    include_history: bool = Field(default=False, description="是否同时检索资料的历史版本")


class AskAnswerOut(BaseModel):
    """问答结果。

    answer 是给人看的自然语言；conditions 和 query 是这次检索的依据，
    回传给前端展示，保证"AI 说了什么"永远能追溯回具体记录。
    """

    question: str
    answer: str
    source: str = Field(description="rule 或 llm")
    conditions: list[str] = Field(default_factory=list, description="解析出的筛选条件")
    total: int
    items: list[ItemBrief] = Field(default_factory=list)
    documents: list[LibraryDocumentHit] = Field(default_factory=list)
    document_total: int = 0
    query: dict = Field(default_factory=dict, description="可直接拼到记录列表的查询参数")
