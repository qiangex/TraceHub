"""变更记录接口模型。"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OpsChangeLogOut(BaseModel):
    """变更记录出参。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    entity_type: str
    entity_id: int
    entity_label: str
    change_group_id: str
    action: str
    field: str | None = None
    label: str | None = None
    old_value: str | None = None
    new_value: str | None = None
    is_secret: bool
    actor_id: int | None = None
    actor_name: str
    occurred_at: datetime
