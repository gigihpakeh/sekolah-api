import ipaddress

from fastapi.testclient import TestClient

from app.main import create_app
from app.security import RateLimiter

KEYS = {"web": "a" * 32, "mobile": "b" * 32}
URL = "/v1/sekolah/10000003"


def headers(name):
    return {"X-API-Key": KEYS[name]}


def test_key_mode(make_client, source):
    client = make_client(auth_mode="key", api_keys=KEYS)
    for bad in ({}, {"X-API-Key": "salah"}, {"X-API-Key": KEYS["web"][:-1]}):
        response = client.get(URL, headers=bad)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "INVALID_API_KEY"
    assert client.get(URL, params={"api_key": KEYS["web"]}).status_code == 401
    assert source.requests == []
    assert client.get(URL, headers=headers("web")).status_code == 200
    assert client.get(URL, headers=headers("mobile")).status_code == 200


def test_auth_runs_before_parameter_validation(make_client):
    client = make_client(auth_mode="key", api_keys=KEYS)
    assert client.get("/v1/sekolah?limit=abc").status_code == 401


def test_rate_limit_is_separate_per_key(make_client, source):
    client = make_client(auth_mode="key", api_keys=KEYS, rate_limit=2)
    remaining = [
        client.get(URL, headers=headers("web")).headers["X-RateLimit-Remaining"] for _ in range(2)
    ]
    assert remaining == ["1", "0"]

    blocked = client.get(URL, headers=headers("web"))
    assert blocked.status_code == 429
    assert 1 <= int(blocked.headers["Retry-After"]) <= 60
    assert client.get(URL, headers=headers("mobile")).status_code == 200
    assert len(source.requests) == 3


def test_zero_means_unlimited(make_client):
    client = make_client(rate_limit=0)
    responses = [client.get(URL) for _ in range(40)]
    assert {r.status_code for r in responses} == {200}
    assert "X-RateLimit-Limit" not in responses[0].headers


def test_window_resets():
    now = [100.0]
    limiter = RateLimiter(1, 60, clock=lambda: now[0])
    assert limiter.hit("a") == (True, 0, 60)
    now[0] += 59
    assert limiter.hit("a") == (False, 0, 1)
    now[0] += 1
    assert limiter.hit("a")[0]


def test_expired_entries_are_removed():
    now = [0.0]
    limiter = RateLimiter(1, 60, clock=lambda: now[0])
    for number in range(100):
        limiter.hit(str(number))
    now[0] = 61
    limiter.hit("baru")
    assert list(limiter._entries) == ["baru"]


def test_public_limit_ignores_spoofed_header(make_client):
    client = make_client(rate_limit=1)
    assert client.get(URL, headers={"X-Forwarded-For": "1.1.1.1"}).status_code == 200
    assert client.get(URL, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 429


def test_trusted_proxy_uses_rightmost_address(make_client):
    client = make_client(ip="127.0.0.1", rate_limit=1, trust_proxy=True)
    assert client.get(URL, headers={"X-Forwarded-For": "9.9.9.9, 1.1.1.1"}).status_code == 200
    assert client.get(URL, headers={"X-Forwarded-For": "8.8.8.8, 1.1.1.1"}).status_code == 429
    assert client.get(URL, headers={"X-Forwarded-For": "2.2.2.2"}).status_code == 200


def test_public_limit_groups_ipv6_by_64(make_client):
    client = make_client(rate_limit=1, trust_proxy=True)
    assert client.get(URL, headers={"X-Forwarded-For": "2001:db8::1"}).status_code == 200
    assert client.get(URL, headers={"X-Forwarded-For": "2001:db8::2"}).status_code == 429
    assert client.get(URL, headers={"X-Forwarded-For": "2001:db8:0:1::1"}).status_code == 200


def test_ip_allowlist(make_client):
    allowed = (ipaddress.ip_network("198.51.100.0/24"),)
    assert make_client(ip="198.51.100.7", allowed_ips=allowed).get(URL).status_code == 200
    assert make_client(ip="::ffff:198.51.100.7", allowed_ips=allowed).get(URL).status_code == 200
    denied = make_client(ip="203.0.113.5", allowed_ips=allowed)
    response = denied.get(URL, headers={"X-Forwarded-For": "198.51.100.7"})
    assert response.status_code == 403
    assert denied.get("/health").status_code == 200


def test_allowlist_and_key_must_both_pass(make_client):
    allowed = (ipaddress.ip_network("198.51.100.0/24"),)
    options = {"auth_mode": "key", "api_keys": KEYS, "allowed_ips": allowed}
    assert make_client(ip="198.51.100.7", **options).get(URL).status_code == 401
    denied = make_client(ip="203.0.113.5", **options).get(URL, headers=headers("web"))
    assert denied.status_code == 403


def test_missing_configuration_closes_the_api(monkeypatch):
    for name in ("AUTH_MODE", "API_KEYS"):
        monkeypatch.delenv(name, raising=False)
    client = TestClient(create_app())
    for path in (URL, "/health"):
        response = client.get(path)
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "CONFIG_ERROR"
