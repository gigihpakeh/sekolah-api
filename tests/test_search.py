import pytest

from app.parser import parse_search
from app.search import Match, Sort, Status, apply, normalize_name

from .conftest import fixture

QUERY = "SMAN 1 CONTOH"


def ids(**options):
    schools = parse_search(fixture("search.html")).schools
    return [school.npsn for school in apply(schools, options.pop("q", QUERY), **options)]


@pytest.mark.parametrize(
    ("left", "right"),
    [
        ("SMAN 1 Bandung", "Sekolah Menengah Atas Negeri 1 BANDUNG"),
        ("SMAN 1 Bandung", "SMA  Negeri 1 Bandung"),
        ("SMPN 2 Solo", "SMP N 2 Solo"),
        ("SMKN 3 Solo", "Sekolah Menengah Kejuruan Negeri 3 Solo"),
        ("SDN 4 Solo", "SD NEGERI 4 SOLO"),
        ("MTsN 2 Solo", "Madrasah Tsanawiyah Negeri 2 Solo"),
        ("SMAN1 Solo", "SMAN 1 Solo"),
        ("SMA Al-Ma'arif", "SMA AL MAARIF"),
    ],
)
def test_equal_names(left, right):
    assert normalize_name(left) == normalize_name(right)


def test_different_names_stay_different():
    assert normalize_name("SMAN 1 Bandung") != normalize_name("SMAN 11 Bandung")
    assert normalize_name("SMAN 1 Bandung") != normalize_name("SMA 1 Bandung")


def test_default_keeps_source_order():
    assert ids() == ["10000001", "10000002", "10000003", "004004", "10000005"]


def test_match_modes():
    assert ids(match=Match.exact) == ["10000003", "004004"]
    assert ids(q="1 CONTOH", match=Match.all) == ["10000002", "10000003", "004004", "10000005"]


def test_relevance_puts_exact_names_first():
    assert ids(sort=Sort.relevance) == ["10000003", "004004", "10000001", "10000002", "10000005"]


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"type": "smp"}, ["10000005"]),
        ({"status": Status.swasta}, ["10000002"]),
        ({"merger": False}, ["10000001", "10000002", "10000003", "004004"]),
        ({"provinsi": "DKI Jakarta"}, ["10000003", "10000005"]),
        ({"provinsi": "prov. d.k.i. jakarta"}, ["10000003", "10000005"]),
        ({"kabupaten": "Kota Contoh"}, ["10000002", "004004"]),
        ({"kabupaten": "Kabupaten Contoh"}, ["10000001"]),
        ({"kabupaten": "contoh"}, ["10000001", "10000002", "004004"]),
        ({"kabupaten": "Kota Contoh Timur"}, ["10000005"]),
        ({"kecamatan": "Melati"}, ["10000002", "004004"]),
        ({"kecamatan": "Kec. Contoh"}, ["10000003"]),
        ({"match": Match.exact, "kabupaten": "Kota Contoh"}, ["004004"]),
    ],
)
def test_filters(options, expected):
    assert ids(**options) == expected
