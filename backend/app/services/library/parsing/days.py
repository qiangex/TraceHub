"""从中文文本里抠「人天」。

素材里的写法很杂，这一处集中处理，别让各家解析器各写一份：
`（4天）`、`(0.5天)`、`【2天】`、`【4天？】`、`【报3天工时】`、
`（2天 + 0.5）`、`一天半`、`半天`。
"""

import re

CN_DIGITS = {
    "半": 0.5,
    "一": 1,
    "两": 2,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}

NUMBER_TOKEN = r"[0-9]+(?:\.[0-9]+)?|[半一两二三四五六七八九十]+"
# 组合进别的正则时必须包成非捕获组，否则里面的 `|` 会把外层分组拆成两个分支
NUMBER = rf"(?:{NUMBER_TOKEN})"

# 括号里带「天」的：全/半角括号、方括号、书名号式都可
BRACKETED_RE = re.compile(rf"[（(【\[]([^）)】\]]{{0,60}}?{NUMBER}\s*天[^）)】\]]{{0,60}}?)[）)】\]]")
# 报 N 天工时（常出现在日期分组的标题上）
REPORT_DAYS_RE = re.compile(rf"报\s*(?P<num>{NUMBER_TOKEN})\s*天")
# 括号里除了「N天」还允许「+ 0.5」这样的补量
EXTRA_RE = re.compile(r"天\s*[+＋]\s*([0-9]+(?:\.[0-9]+)?)")
SIMPLE_RE = re.compile(rf"(?P<num>{NUMBER_TOKEN})\s*天")


def _to_number(token: str) -> float | None:
    """把文本数字转换为浮点数。"""
    token = token.strip()
    if not token:
        return None
    try:
        return float(token)
    except ValueError:
        pass
    if token == "一天半":
        return 1.5
    if token in CN_DIGITS:
        return CN_DIGITS[token]
    # 十一、二十 这类两位中文数字
    if token.startswith("十") and len(token) == 1:
        return 10.0
    if "十" in token:
        head, _, tail = token.partition("十")
        tens = CN_DIGITS.get(head, 1.0) if head else 1.0
        ones = CN_DIGITS.get(tail, 0.0) if tail else 0.0
        return float(tens) * 10 + float(ones)
    return None


def _sum_in_fragment(fragment: str) -> float | None:
    """汇总片段中的人天表达。"""
    total = 0.0
    found = False
    for match in SIMPLE_RE.finditer(fragment):
        value = _to_number(match.group("num"))
        if value is not None:
            total += value
            found = True
    if extra := EXTRA_RE.search(fragment):
        total += float(extra.group(1))
        found = True
    return total if found else None


def extract_days(text: str | None) -> float | None:
    """抽出文本里最可信的那个人天值；抽不到返回 None。"""
    if not text:
        return None

    # 1) 括号里的（4天）/【2天？】，取第一个命中的括号
    if match := BRACKETED_RE.search(text):
        if value := _sum_in_fragment(match.group(1)):
            return value

    # 2) 「报3天工时」
    if match := REPORT_DAYS_RE.search(text):
        if value := _to_number(match.group("num")):
            return value

    return None


def strip_days(text: str) -> str:
    """把括号里的工时标注从正文里去掉，让标题干净。"""
    text = BRACKETED_RE.sub("", text)
    text = REPORT_DAYS_RE.sub("", text)
    return text
