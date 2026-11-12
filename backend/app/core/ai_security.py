"""AI Provider 密钥的加密、解密与展示掩码。"""

import base64
import hashlib
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlparse, urlunparse

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings


@dataclass(frozen=True)
class PinnedAiRequest:
    """一次固定到已校验 IP 的模型请求。"""

    url: str
    host_header: str
    sni_hostname: str | None


def _fernet() -> Fernet:
    """用显式配置或应用 SECRET_KEY 派生稳定的 Fernet 密钥。"""
    source = settings.ai_config_encryption_key or f"{settings.secret_key}:tracehub-ai-provider"
    digest = hashlib.sha256(source.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_api_key(value: str) -> str:
    """加密 API Key，数据库只保存密文。"""
    return _fernet().encrypt(value.encode("utf-8")).decode("ascii")


def decrypt_api_key(value: str | None) -> str | None:
    """解密 API Key；密钥轮换或密文损坏时返回 None。"""
    if not value:
        return None
    try:
        return _fernet().decrypt(value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        return None


def mask_api_key(value: str | None) -> str | None:
    """只展示末四位，避免编辑弹窗把完整密钥带到浏览器。"""
    if not value:
        return None
    if len(value) <= 4:
        return "••••"
    return f"••••••••{value[-4:]}"


def validate_ai_base_url(base_url: str, provider_type: str) -> None:
    """阻止模型地址访问回环、私网或保留地址；本地模型只放行显式白名单。"""
    pin_ai_request_url(base_url, provider_type)


def pin_ai_request_url(url: str, provider_type: str) -> PinnedAiRequest:
    """解析并固定连接 IP，避免校验后 httpx 再次解析时被 DNS rebinding 绕过。"""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Base URL 必须是 http/https 地址")
    if parsed.username or parsed.password:
        raise ValueError("Base URL 不能包含用户名或密码")

    host = parsed.hostname.strip().lower().rstrip(".")
    if provider_type == "local":
        allowed = {
            item.strip().lower().rstrip(".")
            for item in settings.local_ai_allowed_hosts
            if item.strip()
        }
        if host not in allowed:
            raise ValueError("本地模型地址不在允许的主机白名单内")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Base URL 端口不合法") from exc
    default_port = 443 if parsed.scheme == "https" else 80
    try:
        addresses = {
            ipaddress.ip_address(info[4][0])
            for info in socket.getaddrinfo(host, port or default_port, type=socket.SOCK_STREAM)
        }
    except (socket.gaierror, ValueError) as exc:
        raise ValueError("Base URL 主机无法解析") from exc
    if not addresses:
        raise ValueError("Base URL 主机无法解析")

    if provider_type == "local":
        if any(not _is_private_address(address) for address in addresses):
            raise ValueError("本地模型地址必须位于内网或回环网络")
    elif any(not address.is_global for address in addresses):
        raise ValueError("外部模型地址不能指向回环、私网或保留地址")

    address = min(addresses, key=lambda item: (item.version != 4, int(item)))
    pinned_host = f"[{address}]" if address.version == 6 else str(address)
    netloc = f"{pinned_host}:{port}" if port is not None else pinned_host
    pinned_url = urlunparse(
        (
            parsed.scheme,
            netloc,
            parsed.path or "",
            parsed.params,
            parsed.query,
            parsed.fragment,
        )
    )
    host_header = f"[{host}]" if ":" in host else host
    if port is not None and port != default_port:
        host_header = f"{host_header}:{port}"
    return PinnedAiRequest(
        url=pinned_url,
        host_header=host_header,
        sni_hostname=host if parsed.scheme == "https" else None,
    )


def _is_private_address(address: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """判断地址是否落在内网、回环或保留网段。"""
    return address.is_private or address.is_loopback or address.is_link_local
