"""提交说明里的台账引用（`TH-123`）解析。

SVN revision 和 Git webhook 都要从提交说明里找记录编号回写时间线，
正则和取数逻辑只留这一份，避免两个入口各写一套后口径分叉。
"""

import re

from sqlalchemy.orm import Session

from app.models import Item

# 用 lookaround 而不是 \b：Python 的 \b 把汉字也算作单词字符，
# 提交说明里最常见的写法「修复导出问题TH-123」用 \b 是匹配不到的。
REFERENCE_PATTERN = re.compile(r"(?<![0-9A-Za-z])TH-(\d+)(?![0-9])", re.IGNORECASE)


def referenced_item_ids(text: str | None) -> list[int]:
    """取出文本里被引用的记录 ID，按出现顺序去重。"""
    ids: list[int] = []
    for match in REFERENCE_PATTERN.finditer(text or ""):
        item_id = int(match.group(1))
        if item_id not in ids:
            ids.append(item_id)
    return ids


def collect_referenced_items(db: Session, text: str | None) -> list[Item]:
    """取出文本里引用且仍然存在的记录，顺序与文本一致。"""
    items: list[Item] = []
    for item_id in referenced_item_ids(text):
        item = db.get(Item, item_id)
        if item is None or item.deleted_at is not None:
            continue
        items.append(item)
    return items
