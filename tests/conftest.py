from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeSource:
    """Pengganti situs sumber. Mencatat permintaan yang diterimanya."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.status = 200
        self.body: str | None = None
        self.error: Exception | None = None

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.error:
            raise self.error
        default = "search.html" if request.url.path == "/satpen/cari" else "detail.html"
        body = fixture(default) if self.body is None else self.body
        return httpx.Response(self.status, html=body)


@pytest.fixture
def source() -> FakeSource:
    return FakeSource()


@pytest.fixture
def make_client(source):
    def make(ip: str = "203.0.113.5", **settings) -> TestClient:
        settings = {"auth_mode": "public", "rate_limit": 0, **settings}
        app = create_app(Settings(**settings), httpx.MockTransport(source))
        return TestClient(app, client=(ip, 50000), raise_server_exceptions=False)

    return make
