"""AI 问答接口模型。"""

from pydantic import BaseModel, Field

from app.schemas.ledger.item import ItemBrief
from app.schemas.library.document import LibraryDocumentHit


class AiAskRequest(BaseModel):
    """AI 问答请求。"""
    question: str = Field(min_length=1, max_length=500, description="用一句话提问")
    limit: int = Field(default=10, ge=1, le=50, description="最多返回多少条支撑记录")
    use_llm: bool = Field(default=True, description="是否允许调用大模型润色回答")
    include_history: bool = Field(default=False, description="是否同时检索资料的历史版本")


class AiAskAnswerOut(BaseModel):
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
