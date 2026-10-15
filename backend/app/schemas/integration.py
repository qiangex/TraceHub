"""外部接入的请求 / 响应模型。"""

from pydantic import BaseModel, Field, model_validator

from app.models.enums import ItemStatus


class TicketEventIn(BaseModel):
    """外部工单事件的最小报文。

    Jira / 禅道 / 自研系统的字段名各不相同，由各自适配器转换成本模型后再调用，
    所以这里只留两件事：**怎么找到对应的记录**、**这次带来了什么变化**。
    """

    system: str | None = Field(default=None, max_length=32, description="外部系统标识，如 jira / zentao")
    external_id: str | None = Field(default=None, max_length=64, description="外部编号，不含系统前缀")
    external_ref: str | None = Field(
        default=None,
        max_length=128,
        description="完整外部编号 <系统>:<编号>；给了它就不用再给 system / external_id",
    )
    code: str | None = Field(default=None, max_length=32, description="本系统编号，如 TH-12；用它可以反查记录")
    title: str | None = Field(default=None, max_length=255, description="外部标题，只写进时间线做参考")
    status: str | None = Field(default=None, max_length=64, description="外部状态名，如 Done / 已解决")
    event: str | None = Field(default=None, max_length=64, description="事件名，如 issue.updated / 状态变更")
    comment: str | None = Field(default=None, max_length=2000, description="外部备注，写进时间线")
    assignee: str | None = Field(default=None, max_length=64, description="外部处理人")
    url: str | None = Field(default=None, max_length=500, description="外部工单链接")

    @model_validator(mode="after")
    def _need_locator(self) -> "TicketEventIn":
        if not (self.external_ref or self.external_id or self.code):
            raise ValueError("至少要给 external_ref、external_id、code 之一，否则无法定位记录")
        return self

    @property
    def ref(self) -> str | None:
        """本次事件对应的外部编号（完整形式）。"""
        if self.external_ref:
            return self.external_ref.strip()
        if self.external_id:
            system = (self.system or "").strip()
            external_id = self.external_id.strip()
            return f"{system}:{external_id}" if system else external_id
        return None


class TicketEventResult(BaseModel):
    """回执：告诉对方这次事件落到哪条记录、改了什么。"""

    code: str
    id: int
    external_ref: str | None = None
    status: ItemStatus
    linked: bool = Field(description="本次是否新建了外部编号绑定")
    status_changed: bool = Field(description="外部状态是否翻译成本系统状态并已更新")
    log: str = Field(description="写进时间线的文案")
