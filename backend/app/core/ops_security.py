"""运维档案密码的加密、解密与展示掩码。"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _fernet() -> Fernet:
    """用显式配置或应用 SECRET_KEY 派生稳定的 Fernet 密钥。"""
    source = settings.ops_config_encryption_key or f"{settings.secret_key}:tracehub-ops-secret"
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_ops_secret(value: str) -> str:
    """加密运维密码，数据库只保存密文。"""
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_ops_secret(value: str | None) -> str | None:
    """解密运维密码；密钥轮换或密文损坏时返回 None。"""
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        return None


def mask_ops_secret(value: str | None) -> str | None:
    """只展示末四位，避免详情接口把完整密码带到浏览器。"""
    if not value:
        return None
    if len(value) <= 4:
        return "••••"
    return f"••••••••{value[-4:]}"
