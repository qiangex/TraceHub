"""AI 自然语言录入接口模型。"""

from datetime import date

from pydantic import BaseModel, Field

from app.models.enums import ItemPriority, ItemType
from app.schemas.ledger.item import ItemBrief


class AiParseRequest(BaseModel):
    """AI 解析请求。"""
    text: str = Field(min_length=1, max_length=2000, description="自然语言描述")
    project_id: int | None = Field(default=None, description="限定项目，可提高解析准确度")
    use_llm: bool = Field(default=True, description="是否允许调用大模型，关闭则只用内置规则")


class AiSimilarHit(BaseModel):
    """AI 相似命中。"""
    item: ItemBrief
    score: float


class AiParseResultOut(BaseModel):
    """解析草稿。前端可直接填入新建表单，人工确认后再提交。"""

    type: ItemType
    title: str
    description: str | None = None
    due_date: date | None = None
    priority: ItemPriority
    project_id: int | None = None
    project_name: str | None = None
    assignee_id: int | None = None
    assignee_name: str | None = None
    tag_ids: list[int] = Field(default_factory=list)
    tag_names: list[str] = Field(default_factory=list)
    matched: list[str] = Field(default_factory=list, description="命中的解析信号")
    confidence: float = Field(description="解析置信度 0-1")
    source: str = Field(description="rule、llm 或 rule_llm_failed（调了模型但失败、退回规则）")
    similar: list[AiSimilarHit] = Field(default_factory=list, description="可能重复的已有记录")
    warnings: list[str] = Field(default_factory=list, description="名称对不上等可读提示")
