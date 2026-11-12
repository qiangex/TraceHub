"""本地日历日与 UTC 存储时间之间的换算。"""

from datetime import UTC, date, datetime

from app.core.time import local_day_bounds, to_local_date


def test_local_day_bounds_covers_whole_local_day():
    """库里的时间是 UTC，"今天"筛选要覆盖东八区的整个自然日。"""
    start, end = local_day_bounds(date(2026, 10, 16))
    assert start == datetime(2026, 10, 15, 16, 0, 0)
    assert end == datetime(2026, 10, 16, 15, 59, 59, 999999)


def test_local_day_bounds_round_trip():
    """往返回去还应是同一个本地日期，问答给出的 query 才能和列表口径一致。"""
    start, end = local_day_bounds(date(2026, 10, 16))
    assert to_local_date(start) == date(2026, 10, 16)
    assert to_local_date(end) == date(2026, 10, 16)


def test_to_local_date_accepts_aware_datetime():
    """验证带时区时间可以转换为本地日期。"""
    aware = datetime(2026, 10, 15, 20, 30, tzinfo=UTC)
    assert to_local_date(aware) == date(2026, 10, 16)
