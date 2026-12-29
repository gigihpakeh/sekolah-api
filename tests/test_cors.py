URL = "/v1/sekolah/10000003"
SITE = "https://example.com"
KEYS = {"web": "a" * 32}
PREFLIGHT = {
    "Origin": SITE,
    "Access-Control-Request-Method": "GET",
    "Access-Control-Request-Headers": "x-api-key",
}


def test_disabled_by_default(make_client):
    response = make_client().get(URL, headers={"Origin": SITE})
    assert "access-control-allow-origin" not in response.headers


def test_only_listed_origins_are_allowed(make_client):
    client = make_client(cors_origins=(SITE,))
    allowed = client.get(URL, headers={"Origin": SITE})
    assert allowed.headers["access-control-allow-origin"] == SITE
    denied = client.get(URL, headers={"Origin": "https://example.org"})
    assert "access-control-allow-origin" not in denied.headers


def test_wildcard(make_client):
    response = make_client(cors_origins=("*",)).get(URL, headers={"Origin": SITE})
    assert response.headers["access-control-allow-origin"] == "*"


def test_preflight_needs_no_key_and_uses_no_quota(make_client, source):
    client = make_client(auth_mode="key", api_keys=KEYS, rate_limit=1, cors_origins=(SITE,))
    for _ in range(3):
        response = client.options(URL, headers=PREFLIGHT)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == SITE
        assert "x-api-key" in response.headers["access-control-allow-headers"].lower()
    assert source.requests == []
    headers = {"Origin": SITE, "X-API-Key": KEYS["web"]}
    assert client.get(URL, headers=headers).status_code == 200


def test_errors_are_readable_by_the_browser(make_client):
    client = make_client(auth_mode="key", api_keys=KEYS, cors_origins=(SITE,))
    response = client.get(URL, headers={"Origin": SITE})
    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == SITE


def test_origin_does_not_replace_the_key(make_client):
    client = make_client(auth_mode="key", api_keys=KEYS, cors_origins=("*",))
    assert client.get(URL, headers={"Origin": SITE}).status_code == 401
