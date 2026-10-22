"""密码哈希与 JWT 令牌。"""

from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import settings


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str | int, extra: dict[str, Any] | None = None) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(subject),
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except jwt.PyJWTError:
        return None
    if payload.get("type") == "calendar":
        return None
    return payload


def create_calendar_feed_token(user_id: int) -> str:
    """签发长期只读的日历订阅令牌，只能读取该用户数据范围内的到期记录。"""
    payload = {"sub": str(user_id), "type": "calendar"}
    return jwt.encode(payload, settings.calendar_token, algorithm=settings.algorithm)


def decode_calendar_feed_token(token: str) -> int | None:
    """校验日历订阅令牌并返回用户 ID；它与登录令牌使用不同密钥。"""
    if not settings.calendar_token:
        return None
    try:
        payload = jwt.decode(token, settings.calendar_token, algorithms=[settings.algorithm])
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "calendar" or not str(payload.get("sub", "")).isdigit():
        return None
    return int(payload["sub"])
