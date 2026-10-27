"""SVN 密码的加密与解密。"""

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


def _fernet() -> Fernet:
    source = settings.svn_password_encryption_key or f"{settings.secret_key}:tracehub-svn"
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_svn_password(value: str) -> str:
    """加密 SVN 密码，数据库只保存密文。"""
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_svn_password(value: str | None) -> str | None:
    """解密 SVN 密码；密钥变化或密文损坏时返回 None。"""
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        return None
