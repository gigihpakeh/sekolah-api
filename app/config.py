"""Membaca dan memeriksa konfigurasi dari environment variable."""

import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

MIN_KEY_LENGTH = 32
_KEY_NAME = re.compile(r"[A-Za-z0-9_-]+")
_ORIGIN = re.compile(r"https?://[a-z0-9.-]+(:\d{1,5})?")

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


class ConfigError(ValueError):
    """Konfigurasi tidak valid. Pesannya tidak boleh memuat isi API key."""


@dataclass(frozen=True)
class Settings:
    auth_mode: str = "key"
    api_keys: Mapping[str, str] = field(default_factory=dict, repr=False)
    rate_limit: int = 30
    rate_limit_window: int = 60
    allowed_ips: tuple[IPNetwork, ...] = ()
    trust_proxy: bool = False
    cors_origins: tuple[str, ...] = ()
    upstream_timeout: int = 60


def _integer(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigError(f"{name} harus berupa bilangan bulat.") from None
    if not low <= value <= high:
        raise ConfigError(f"{name} harus antara {low} dan {high}.")
    return value


def _boolean(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = env.get(name, "").strip().lower()
    if not raw:
        return default
    if raw not in ("true", "false"):
        raise ConfigError(f"{name} harus true atau false.")
    return raw == "true"


def _api_keys(raw: str) -> dict[str, str]:
    keys: dict[str, str] = {}
    entries = [entry.strip() for entry in raw.split(",") if entry.strip()]
    for number, entry in enumerate(entries, start=1):
        name, separator, key = (part.strip() for part in entry.partition(":"))
        if not separator or not _KEY_NAME.fullmatch(name):
            raise ConfigError(
                f"API_KEYS bagian ke-{number} harus berformat nama:key. "
                "Nama hanya boleh huruf, angka, _ dan -."
            )
        if len(key) < MIN_KEY_LENGTH:
            raise ConfigError(
                f"Key '{name}' di API_KEYS terlalu pendek, minimal {MIN_KEY_LENGTH} karakter."
            )
        if not key.isascii() or not key.isprintable() or " " in key:
            raise ConfigError(f"Key '{name}' di API_KEYS memuat karakter yang tidak didukung.")
        if name in keys:
            raise ConfigError(f"Nama '{name}' dipakai lebih dari sekali di API_KEYS.")
        if key in keys.values():
            raise ConfigError(f"Key '{name}' di API_KEYS sama dengan key lain.")
        keys[name] = key
    return keys


def _networks(raw: str) -> tuple[IPNetwork, ...]:
    networks = []
    for entry in (part.strip() for part in raw.split(",")):
        if not entry:
            continue
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            raise ConfigError(f"ALLOWED_IPS memuat nilai yang tidak valid: {entry}") from None
    return tuple(networks)


def _origins(raw: str) -> tuple[str, ...]:
    origins = [part.strip().lower().rstrip("/") for part in raw.split(",") if part.strip()]
    if "*" in origins:
        if len(origins) > 1:
            raise ConfigError("CORS_ORIGINS berisi * tidak boleh digabung dengan asal lain.")
        return ("*",)
    for origin in origins:
        if not _ORIGIN.fullmatch(origin):
            raise ConfigError(
                f"CORS_ORIGINS memuat nilai yang tidak valid: {origin}. "
                "Contoh yang benar: https://example.com"
            )
    return tuple(origins)


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    env = os.environ if env is None else env

    auth_mode = env.get("AUTH_MODE", "").strip().lower() or "key"
    if auth_mode not in ("key", "public"):
        raise ConfigError("AUTH_MODE harus key atau public.")

    api_keys = _api_keys(env.get("API_KEYS", ""))
    if auth_mode == "key" and not api_keys:
        raise ConfigError("API_KEYS belum diisi. Isi dengan nama:key, atau pakai AUTH_MODE=public.")

    return Settings(
        auth_mode=auth_mode,
        api_keys=api_keys,
        rate_limit=_integer(env, "RATE_LIMIT", 30, 0, 1_000_000),
        rate_limit_window=_integer(env, "RATE_LIMIT_WINDOW", 60, 1, 86_400),
        allowed_ips=_networks(env.get("ALLOWED_IPS", "")),
        trust_proxy=_boolean(env, "TRUST_PROXY", default=env.get("VERCEL") == "1"),
        cors_origins=_origins(env.get("CORS_ORIGINS", "")),
        upstream_timeout=_integer(env, "UPSTREAM_TIMEOUT", 60, 1, 280),
    )
