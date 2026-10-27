"""喂给大模型的文本的统一预算保护。

各地构造 prompt 时都会把系统里的名单、记录列表拼进来，这些量级不可控
（项目/成员可能有几千个）。这里提供两个小工具，把所有上下文控制在预算内，
防止把上下文窗口撑爆或让费用失控。文档分块则用本模块的常量。

字符数只是 token 数的粗略代理：中文接近 1 字符 ≈ 1 token，这里用字符串长度
估算足够保守，避免在每处都手动算 token。
"""

# 名单（项目/成员/标签）拼成一句时的预算：名称对齐用，不需要全量
NAME_LIST_CHARS = 2000
# 单段文档文本的最大长度：与既有 CHUNK_SIZE 保持一致
CHUNK_CHARS = 4000


def truncate(text: str, limit: int) -> str:
    """超过 limit 字就截断并补省略号，避免静默把长文本塞给模型。"""
    if not text or len(text) <= limit:
        return text
    return text[:limit] + "…"


def join_names(names: list[str] | None, limit: int = NAME_LIST_CHARS) -> str:
    """把一批名称用顿号拼起来并限制预算，超出部分丢弃并提示。"""
    names = [name for name in (names or []) if name]
    if not names:
        return ""
    joined = "、".join(names)
    if len(joined) <= limit:
        return joined
    # 逐名追加，保证预算内尽可能多地带上名字
    kept: list[str] = []
    size = 0
    for name in names:
        add = (len(name) + 1) if kept else len(name)  # 顿号占 1 字
        if kept and size + add > limit:
            break
        kept.append(name)
        size += add
    return "、".join(kept) + "…"
