"""领域枚举。

统一用字符串常量存储，避免各家数据库原生枚举类型的迁移差异。
"""

from enum import StrEnum


class ItemType(StrEnum):
    """记录类型。"""

    REQUIREMENT = "requirement"  # 需求
    ISSUE = "issue"  # 整改问题
    FOLLOWUP = "followup"  # 待跟进


class ItemStatus(StrEnum):
    """处理状态。"""

    PENDING = "pending"  # 待处理
    IN_PROGRESS = "in_progress"  # 处理中
    DONE = "done"  # 已完成
    ON_HOLD = "on_hold"  # 挂起
    WONT_DO = "wont_do"  # 不做


class Priority(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class UserRole(StrEnum):
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


class MenuType(StrEnum):
    """菜单类型：目录 M、页面 C、按钮 F。"""

    DIRECTORY = "M"
    MENU = "C"
    BUTTON = "F"


class DataScope(StrEnum):
    """角色可访问的数据范围，使用 1–6 编号。"""

    ALL = "1"
    CUSTOM = "2"
    DEPARTMENT = "3"
    DEPARTMENT_AND_CHILDREN = "4"
    SELF = "5"
    DEPARTMENT_AND_CHILDREN_OR_SELF = "6"


class LogKind(StrEnum):
    """跟进记录的类别。"""

    COMMENT = "comment"  # 人工留言
    STATUS_CHANGE = "status_change"  # 状态流转
    FIELD_CHANGE = "field_change"  # 字段变更
    SYSTEM = "system"  # 系统事件
    EXTERNAL = "external"  # 外部系统写入（IM / Git 等）


class WorklogKind(StrEnum):
    """报工类别。

    actual 是正常报工；adjust 用于事后修正（报错了冲掉或补齐），
    保留在明细里可追溯，统计时一并计入。
    """

    ACTUAL = "actual"  # 实际报工
    ADJUST = "adjust"  # 事后调整


# 中文展示名，供前端与导出复用
ITEM_TYPE_LABELS = {
    ItemType.REQUIREMENT: "需求",
    ItemType.ISSUE: "整改问题",
    ItemType.FOLLOWUP: "待跟进",
}

ITEM_STATUS_LABELS = {
    ItemStatus.PENDING: "待处理",
    ItemStatus.IN_PROGRESS: "处理中",
    ItemStatus.DONE: "已完成",
    ItemStatus.ON_HOLD: "挂起",
    ItemStatus.WONT_DO: "不做",
}

PRIORITY_LABELS = {Priority.HIGH: "高", Priority.MEDIUM: "中", Priority.LOW: "低"}

WORKLOG_KIND_LABELS = {
    WorklogKind.ACTUAL: "实际报工",
    WorklogKind.ADJUST: "事后调整",
}

# 视为"已结束"的状态
CLOSED_STATUSES = {ItemStatus.DONE, ItemStatus.WONT_DO}
