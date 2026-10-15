"""时间处理的唯一入口。

约定：数据库里的时间列统一存 **UTC 且不带时区**（见 `db/base.py` 的 `utcnow`），
而页面上说的"今天""本周"指的是**本地日历日**。两者在边界上必须换算，
否则东八区凌晨 0 点到 8 点之间创建的记录会被算到前一天，
按"今天 / 昨天"筛选时就会漏掉它们。
"""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def local_zone() -> ZoneInfo:
    """当前配置的本地时区。"""
    return ZoneInfo(get_settings().timezone)


def local_today() -> date:
    """本地时区下的今天。所有"是否超期""是否今日到期"的判断都用它。"""
    return datetime.now(local_zone()).date()


def local_day_bounds(day: date) -> tuple[datetime, datetime]:
    """本地日历日 → 覆盖这一整天的 UTC 时间区间（两端都含）。"""
    zone = local_zone()
    start = datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
    end = datetime.combine(day, time.max, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
    return start, end


def to_local_date(moment: datetime) -> date:
    """把库里的 UTC 时间还原成本地日历日。带时区的值按原时区处理，不带时区的按 UTC 处理。"""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(local_zone()).date()
