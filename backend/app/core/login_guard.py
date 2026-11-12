"""登录失败限流。"""

import threading
import time
from collections import OrderedDict, deque

from fastapi import HTTPException, status

from app.core.config import settings

_MAX_TRACKED_KEYS = 10_000
_attempts: OrderedDict[str, deque[float]] = OrderedDict()
_lock = threading.Lock()


def ensure_login_allowed(key: str, limit: int) -> None:
    """在窗口内失败次数达到指定上限时拒绝继续尝试。"""
    now = time.monotonic()
    with _lock:
        attempts = _attempts.get(key)
        if attempts is None:
            return
        _prune(attempts, now)
        if not attempts:
            _attempts.pop(key, None)
            return
        _attempts.move_to_end(key)
        if len(attempts) >= limit:
            retry_after = max(1, int(settings.login_window_seconds - (now - attempts[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="登录尝试过于频繁，请稍后再试",
                headers={"Retry-After": str(retry_after)},
            )


def record_login_failure(key: str) -> None:
    """记录一次登录失败，用于进程内限流。"""
    now = time.monotonic()
    with _lock:
        attempts = _attempts.get(key)
        if attempts is None:
            attempts = deque()
            _attempts[key] = attempts
            # 账号名可以无限变化；限制键数量，避免失败记录本身变成内存放大入口。
            if len(_attempts) > _MAX_TRACKED_KEYS:
                _attempts.popitem(last=False)
        else:
            _prune(attempts, now)
            _attempts.move_to_end(key)
        attempts.append(now)


def clear_login_failures(key: str) -> None:
    """清空账号和来源的登录失败计数。"""
    with _lock:
        _attempts.pop(key, None)


def reset_login_failures() -> None:
    """测试和运维手动解锁时清空全部计数。"""
    with _lock:
        _attempts.clear()


def _prune(attempts: deque[float], now: float) -> None:
    """清理过期的登录失败记录。"""
    cutoff = now - settings.login_window_seconds
    while attempts and attempts[0] <= cutoff:
        attempts.popleft()
