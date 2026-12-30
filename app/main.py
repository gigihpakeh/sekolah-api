"""Pemain inti lho ya"""

import logging
from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import models, search
from .client import SourceClient
from .config import ConfigError, Settings, load_settings
from .errors import ApiError
from .parser import parse_detail, parse_search
from .security import RateLimiter, guard

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("sekolah_api")

VERSION = "1.1.0"
SOURCE_LIMIT = 100
DESCRIPTION = (
    "Pembungkus **tidak resmi** untuk pencarian satuan pendidikan di "
    "referensi.data.kemendikdasmen.go.id. Tidak berafiliasi dengan Kemendikdasmen. "
    "Setiap permintaan mengambil data langsung dari situs tersebut, tanpa cache."
)
ERRORS = {
    400: "Parameter tidak valid",
    401: "API key tidak ada atau salah",
    403: "IP tidak diizinkan",
    429: "Rate limit terlampaui",
    502: "Situs sumber galat atau strukturnya berubah",
    503: "Konfigurasi server belum benar",
    504: "Situs sumber terlalu lama merespons",
}


def _responses(*extra: tuple[int, str]) -> dict:
    return {
        status: {"model": models.Galat, "description": text}
        for status, text in sorted([*ERRORS.items(), *extra])
    }


router = APIRouter(prefix="/v1", dependencies=[Depends(guard)], tags=["Sekolah"])
RegionFilter = Annotated[str | None, Query(max_length=100)]


@router.get("/sekolah", summary="Cari sekolah", responses=_responses())
async def search_schools(
    request: Request,
    q: Annotated[
        str,
        Query(description="Kata kunci, 5 sampai 100 karakter", examples=["SMAN 1 BANDUNG"]),
    ],
    match: Annotated[
        search.Match,
        Query(description="any: apa adanya; all: nama memuat semua kata; exact: nama sama persis"),
    ] = search.Match.any,
    sort: Annotated[
        search.Sort, Query(description="source: urutan situs; relevance: paling cocok dulu")
    ] = search.Sort.source,
    type: Annotated[
        str | None, Query(max_length=50, description="Bentuk pendidikan, misalnya SMA")
    ] = None,
    status: search.Status | None = None,
    merger: Annotated[
        bool, Query(description="false menyembunyikan sekolah berlabel merger")
    ] = True,
    provinsi: RegionFilter = None,
    kabupaten: RegionFilter = None,
    kecamatan: RegionFilter = None,
    limit: Annotated[int, Query(ge=1, le=SOURCE_LIMIT)] = SOURCE_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> models.HasilPencarian:
    q = q.strip()
    if not 5 <= len(q) <= 100:
        raise ApiError(400, "INVALID_PARAMETER", "q: harus 5 sampai 100 karakter.")

    page = parse_search(await request.app.state.source.search(q))
    result = search.apply(
        page.schools,
        q,
        match=match,
        sort=sort,
        type=type,
        status=status,
        merger=merger,
        provinsi=provinsi,
        kabupaten=kabupaten,
        kecamatan=kecamatan,
    )
    return models.HasilPencarian(
        data=result[offset : offset + limit],
        meta=models.Meta(
            source_count=len(page.schools),
            filtered_count=len(result),
            limit=limit,
            offset=offset,
            truncated=len(page.schools) >= SOURCE_LIMIT,
            suggestion=page.suggestion,
        ),
    )


@router.get(
    "/sekolah/{npsn}",
    summary="Detail satu sekolah",
    responses=_responses((404, "Sekolah tidak ditemukan")),
)
async def school_detail(
    request: Request,
    npsn: Annotated[str, Path(pattern=r"^[A-Za-z0-9]{1,20}$", examples=["20219271"])],
) -> models.HasilDetail:
    return models.HasilDetail(data=parse_detail(await request.app.state.source.detail(npsn)))


def _error(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status, headers)


async def _on_api_error(_: Request, exc: ApiError) -> JSONResponse:
    if exc.status >= 500:
        logger.error("%s: %s", exc.code, exc.message)
    return _error(exc.status, exc.code, exc.message, exc.headers)


async def _on_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    details = "; ".join(f"{item['loc'][-1]}: {item['msg']}" for item in exc.errors())
    return _error(400, "INVALID_PARAMETER", details)


async def _on_http_error(_: Request, exc: HTTPException) -> JSONResponse:
    codes = {
        404: ("ROUTE_NOT_FOUND", "Alamat ini tidak ada. Lihat /docs."),
        405: ("METHOD_NOT_ALLOWED", "Metode HTTP tidak didukung."),
    }
    code, message = codes.get(exc.status_code, ("HTTP_ERROR", str(exc.detail)))
    return _error(exc.status_code, code, message, dict(exc.headers or {}))


async def _on_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    return _error(500, "INTERNAL_ERROR", "Terjadi galat di dalam API.")


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    config_error = None
    if settings is None:
        try:
            settings = load_settings()
        except ConfigError as exc:
            config_error = str(exc)
            settings = Settings()
            logger.error("Konfigurasi tidak valid: %s", config_error)

    app = FastAPI(title="Sekolah API", version=VERSION, description=DESCRIPTION)
    app.state.settings = settings
    app.state.config_error = config_error
    app.state.limiter = RateLimiter(settings.rate_limit, settings.rate_limit_window)
    app.state.source = SourceClient(settings.upstream_timeout, transport)

    app.add_exception_handler(ApiError, _on_api_error)
    app.add_exception_handler(RequestValidationError, _on_validation_error)
    app.add_exception_handler(HTTPException, _on_http_error)
    app.add_exception_handler(Exception, _on_unexpected_error)

    @app.middleware("http")
    async def disable_caching(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_methods=["GET"],
            allow_headers=["X-API-Key"],
            expose_headers=[
                "Retry-After",
                "X-RateLimit-Limit",
                "X-RateLimit-Remaining",
                "X-RateLimit-Reset",
            ],
        )

    @app.get("/", include_in_schema=False)
    async def index() -> dict[str, str]:
        return {"name": "Sekolah API", "version": VERSION, "docs": "/docs", "health": "/health"}

    @app.get("/health", summary="Periksa apakah API siap", tags=["Sistem"])
    async def health() -> JSONResponse:
        if config_error:
            return _error(503, "CONFIG_ERROR", config_error)
        return JSONResponse({"status": "ok"})

    app.include_router(router)

    def openapi() -> dict:
        if not app.openapi_schema:
            schema = get_openapi(
                title=app.title,
                version=app.version,
                description=app.description,
                routes=app.routes,
            )
            for path in schema["paths"].values():
                for operation in path.values():
                    operation["responses"].pop("422", None)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = openapi
    return app


app = create_app()
