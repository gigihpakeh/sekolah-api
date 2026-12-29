import pytest

from app.config import ConfigError, load_settings

KEY_A, KEY_B = "a" * 32, "b" * 32


def test_defaults_require_a_key():
    with pytest.raises(ConfigError, match="API_KEYS belum diisi"):
        load_settings({})


def test_single_and_multiple_keys():
    assert load_settings({"API_KEYS": f"web:{KEY_A}"}).api_keys == {"web": KEY_A}
    many = load_settings({"API_KEYS": f"web:{KEY_A}, mobile:{KEY_B},"})
    assert many.api_keys == {"web": KEY_A, "mobile": KEY_B}
    assert (many.auth_mode, many.rate_limit, many.rate_limit_window) == ("key", 30, 60)


@pytest.mark.parametrize(
    "env",
    [
        {"API_KEYS": KEY_A},
        {"API_KEYS": "web:pendek"},
        {"API_KEYS": f"web:{KEY_A},web:{KEY_B}"},
        {"API_KEYS": f"web:{KEY_A},mobile:{KEY_A}"},
        {"AUTH_MODE": "publik"},
        {"AUTH_MODE": "public", "RATE_LIMIT": "-1"},
        {"AUTH_MODE": "public", "RATE_LIMIT": "banyak"},
        {"AUTH_MODE": "public", "RATE_LIMIT_WINDOW": "0"},
        {"AUTH_MODE": "public", "ALLOWED_IPS": "bukan-ip"},
        {"AUTH_MODE": "public", "TRUST_PROXY": "ya"},
        {"AUTH_MODE": "public", "CORS_ORIGINS": "example.com"},
        {"AUTH_MODE": "public", "CORS_ORIGINS": "https://example.com/halaman"},
        {"AUTH_MODE": "public", "CORS_ORIGINS": "*,https://example.com"},
    ],
)
def test_invalid_values_are_rejected_without_leaking_keys(env):
    with pytest.raises(ConfigError) as caught:
        load_settings(env)
    assert KEY_A not in str(caught.value)


def test_keys_are_hidden_from_repr():
    assert KEY_A not in repr(load_settings({"API_KEYS": f"web:{KEY_A}"}))


def test_proxy_is_trusted_by_default_only_on_vercel():
    assert not load_settings({"AUTH_MODE": "public"}).trust_proxy
    assert load_settings({"AUTH_MODE": "public", "VERCEL": "1"}).trust_proxy
    env = {"AUTH_MODE": "public", "VERCEL": "1", "TRUST_PROXY": "false"}
    assert not load_settings(env).trust_proxy


def test_cors_origins():
    def origins(raw):
        return load_settings({"AUTH_MODE": "public", "CORS_ORIGINS": raw}).cors_origins

    assert origins("") == ()
    assert origins("*") == ("*",)
    expected = ("https://example.com", "http://localhost:3000")
    assert origins("https://Example.com/, http://localhost:3000") == expected
