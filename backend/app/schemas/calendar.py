"""日历订阅相关的响应模型。"""

from pydantic import BaseModel, Field


class CalendarStatus(BaseModel):
    """订阅状态。前端据此决定是"复制地址"还是提示去配置令牌。"""

    enabled: bool = Field(description="是否已配置 CALENDAR_TOKEN")
    url: str | None = Field(default=None, description="订阅地址（相对路径，含只读令牌）")
