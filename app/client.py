"""Mengambil halaman dari situs sumber."""

import asyncio

import httpx

from .errors import ApiError

BASE_URL = "https://referensi.data.kemendikdasmen.go.id"
NOT_FOUND_TEXT = "Data sekolah tidak ditemukan"


class SourceClient:
    def __init__(self, timeout: float, transport: httpx.AsyncBaseTransport | None = None):
        self._timeout = timeout
        self._transport = transport

    async def _get(self, path: str, params: dict[str, str] | None = None) -> httpx.Response:
        try:
            # httpx membatasi waktu per tahap; asyncio.timeout membatasi totalnya.
            async with (
                asyncio.timeout(self._timeout),
                httpx.AsyncClient(
                    base_url=BASE_URL,
                    timeout=self._timeout,
                    transport=self._transport,
                    headers={"User-Agent": "sekolah-api/1.0", "Accept": "text/html"},
                ) as http,
            ):
                return await http.get(path, params=params)
        except (TimeoutError, httpx.TimeoutException):
            raise ApiError(
                504, "UPSTREAM_TIMEOUT", "Situs sumber tidak merespons dalam batas waktu."
            ) from None
        except httpx.HTTPError:
            raise ApiError(502, "UPSTREAM_ERROR", "Situs sumber tidak dapat dihubungi.") from None

    @staticmethod
    def _html(response: httpx.Response) -> str:
        if response.status_code != 200:
            raise ApiError(
                502, "UPSTREAM_ERROR", f"Situs sumber membalas HTTP {response.status_code}."
            )
        return response.text

    async def search(self, query: str) -> str:
        return self._html(await self._get("/satpen/cari", {"q": query}))

    async def detail(self, npsn: str) -> str:
        response = await self._get(f"/satpen/detail/{npsn}")
        if response.status_code == 404 and NOT_FOUND_TEXT in response.text:
            raise ApiError(404, "NOT_FOUND", "Data sekolah tidak ditemukan.")
        return self._html(response)
