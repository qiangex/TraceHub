"""运维档案路由公共依赖与参数。"""

from typing import Annotated

from fastapi import Query

from app.core.menu_access import OPS_READ_MENUS, OPS_WRITE_MENUS

PageParam = Annotated[int, Query(ge=1)]
PageSizeParam = Annotated[int, Query(ge=1, le=200, alias="pageSize")]

__all__ = ["OPS_READ_MENUS", "OPS_WRITE_MENUS", "PageParam", "PageSizeParam"]
