"""Penyeragaman nama, penyaringan, dan pengurutan hasil pencarian.

Semuanya bekerja pada baris yang sudah dikembalikan situs sumber (maksimal 100).
"""

import re
from collections.abc import Iterable
from enum import StrEnum

from .models import SekolahRingkas


class Match(StrEnum):
    any = "any"
    all = "all"
    exact = "exact"


class Sort(StrEnum):
    source = "source"
    relevance = "relevance"


class Status(StrEnum):
    negeri = "negeri"
    swasta = "swasta"


_LONG_FORMS = [
    (re.compile(rf"\b{long}\b"), short)
    for long, short in (
        ("SEKOLAH DASAR", "SD"),
        ("SEKOLAH MENENGAH PERTAMA", "SMP"),
        ("SEKOLAH MENENGAH ATAS", "SMA"),
        ("SEKOLAH MENENGAH KEJURUAN", "SMK"),
        ("SEKOLAH LUAR BIASA", "SLB"),
        ("MADRASAH IBTIDAIYAH", "MI"),
        ("MADRASAH TSANAWIYAH", "MTS"),
        ("MADRASAH ALIYAH", "MA"),
    )
]
_LEVELS = "TK|SD|SMP|SMA|SMK|SLB|MI|MTS|MA"
_STATE_SCHOOL = re.compile(rf"\b({_LEVELS}) (?:NEGERI|N)\b")
_JOINED_NUMBER = re.compile(rf"\b((?:{_LEVELS})N?)(\d+)\b")


def normalize_name(name: str) -> str:
    """'SMA Negeri 1 Bandung' dan 'SMAN 1 BANDUNG' menjadi teks yang sama."""
    text = re.sub(r"['’`]", "", name.upper())
    text = " ".join(re.sub(r"[^\w]+", " ", text).split())
    for pattern, short in _LONG_FORMS:
        text = pattern.sub(short, text)
    text = _STATE_SCHOOL.sub(r"\1N", text)
    return _JOINED_NUMBER.sub(r"\1 \2", text)


def _compact(text: str | None) -> str:
    return re.sub(r"[\W_]+", "", (text or "").casefold())


def _region(text: str | None) -> str:
    """Membuang awalan 'Prov.' atau 'Kec.' lalu tanda baca, sehingga 'DKI' = 'D.K.I.'."""
    prefix = r"^\s*(?:provinsi|prov|kecamatan|kec)\b\.?"
    return _compact(re.sub(prefix, "", (text or "").casefold()))


def _regency(text: str | None) -> tuple[str | None, str]:
    """'Kab. Bandung' menjadi ('kab', 'bandung'). Tanpa awalan, jenisnya None."""
    found = re.match(
        r"\s*(?:(kabupaten|kab|kota)\b\.?\s*(?:(?:administrasi|adm)\b\.?)?)?(.*)",
        (text or "").casefold(),
        re.DOTALL,
    )
    kind, name = found.groups()
    return (kind[:3] if kind else None), _compact(name)


def _same_regency(wanted: str, actual: str | None) -> bool:
    wanted_kind, wanted_name = _regency(wanted)
    kind, name = _regency(actual)
    return wanted_name == name and wanted_kind in (None, kind)


def _rank(school: SekolahRingkas, query: str) -> int:
    """0: nama sama persis, 1: nama memuat semua kata, 2: lainnya."""
    name = normalize_name(school.nama)
    if name == query:
        return 0
    return 1 if set(query.split()) <= set(name.split()) else 2


def apply(
    schools: Iterable[SekolahRingkas],
    query: str,
    *,
    match: Match = Match.any,
    sort: Sort = Sort.source,
    type: str | None = None,
    status: Status | None = None,
    merger: bool = True,
    provinsi: str | None = None,
    kabupaten: str | None = None,
    kecamatan: str | None = None,
) -> list[SekolahRingkas]:
    normalized = normalize_name(query)
    worst_rank = {Match.any: 2, Match.all: 1, Match.exact: 0}[match]
    result = [
        school
        for school in schools
        if _rank(school, normalized) <= worst_rank
        and (not type or _compact(school.type) == _compact(type))
        and (not status or _compact(school.status) == status)
        and (merger or not school.merger)
        and (not provinsi or _region(school.wilayah.provinsi) == _region(provinsi))
        and (not kabupaten or _same_regency(kabupaten, school.wilayah.kabupaten))
        and (not kecamatan or _region(school.wilayah.kecamatan) == _region(kecamatan))
    ]
    if sort is Sort.relevance:
        result.sort(key=lambda school: _rank(school, normalized))
    return result
