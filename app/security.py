"""Whitelist IP, API key, dan rate limit."""

import hmac
import ipaddress
import logging
import math
import time
from collections.abc import Callable

from fastapi import Request, Response, Security
from fastapi.security import APIKeyHeader

from .config import Settings
from .errors import ApiError

logger = logging.getLogger("sekolah_api")

api_key_header = APIKeyHeader(
    name="X-API-Key", auto_error=False, description="Wajib pada AUTH_MODE=key."
)

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address


class RateLimiter:
    """Menghitung permintaan per identitas dalam jendela waktu tetap, di memori proses ini."""

    def __init__(self, limit: int, window: int, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._entries: dict[str, tuple[float, int]] = {}
        self._next_cleanup = 0.0

    def hit(self, identity: str) -> tuple[bool, int, int]:
        """Mengembalikan (diizinkan, sisa jatah, detik sampai jendela berakhir)."""
        now = self._clock()
        if now >= self._next_cleanup:
            self._entries = {k: v for k, v in self._entries.items() if v[0] > now}
            self._next_cleanup = now + self.window

        end, count = self._entries.get(identity, (0.0, 0))
        if end <= now:
            end, count = now + self.window, 0
        allowed = count < self.limit
        if allowed:
            count += 1
        self._entries[identity] = (end, count)
        return allowed, self.limit - count, math.ceil(end - now)


def client_ip(request: Request, trust_proxy: bool) -> IPAddress | None:
    raw = request.client.host if request.client else ""
    if trust_proxy:
        forwarded = ",".join(request.headers.getlist("x-forwarded-for"))
        raw = forwarded.rsplit(",", 1)[-1].strip() or raw
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return None
    return getattr(address, "ipv4_mapped", None) or address


def _public_identity(address: IPAddress | None) -> str:
    if address is None:
        return "ip:tidak-dikenal"
    if address.version == 6:
        return f"ip:{ipaddress.ip_network((address, 64), strict=False)}"
    return f"ip:{address}"


def _key_name(settings: Settings, provided: str | None) -> str:
    match = None
    candidate = (provided or "").encode()
    for name, key in settings.api_keys.items():
        if hmac.compare_digest(candidate, key.encode()):
            match = name
    if match is None:
        raise ApiError(401, "INVALID_API_KEY", "Header X-API-Key tidak ada atau salah.")
    return match


async def guard(
    request: Request, response: Response, api_key: str | None = Security(api_key_header)
) -> None:
    """Dijalankan sebelum setiap endpoint data: whitelist IP, lalu API key, lalu rate limit."""
    if request.app.state.config_error:
        raise ApiError(503, "CONFIG_ERROR", request.app.state.config_error)
    settings: Settings = request.app.state.settings
    limiter: RateLimiter = request.app.state.limiter

    address = client_ip(request, settings.trust_proxy)
    if settings.allowed_ips and (
        address is None or not any(address in network for network in settings.allowed_ips)
    ):
        raise ApiError(403, "IP_NOT_ALLOWED", "Alamat IP ini tidak diizinkan.")

    if settings.auth_mode == "key":
        name = _key_name(settings, api_key)
        identity = f"key:{name}"
        logger.info("%s %s key=%s", request.method, request.url.path, name)
    else:
        identity = _public_identity(address)

    if settings.rate_limit == 0:
        return
    allowed, remaining, reset = limiter.hit(identity)
    headers = {
        "X-RateLimit-Limit": str(settings.rate_limit),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": str(reset),
    }
    if not allowed:
        raise ApiError(
            429,
            "RATE_LIMITED",
            f"Batas permintaan terlampaui. Coba lagi dalam {reset} detik.",
            {**headers, "Retry-After": str(reset)},
        )
    response.headers.update(headers)
