"""Error dikembalikan dengan bentuk seragam."""

from collections.abc import Mapping


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, headers: Mapping[str, str] | None = None
    ):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = dict(headers or {})


def upstream_changed(detail: str) -> ApiError:
    """Struktur halaman sumber tidak dikenali. Jangan pernah dianggap sebagai hasil kosong."""
    return ApiError(
        502, "UPSTREAM_CHANGED", f"Struktur halaman situs sumber tidak dikenali: {detail}."
    )
