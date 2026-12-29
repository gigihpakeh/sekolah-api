import httpx
import pytest

from .conftest import fixture


def code(response):
    return response.json()["error"]["code"]


def test_search_passes_query_through(make_client, source):
    response = make_client().get("/v1/sekolah", params={"q": " SMA & Co 1+1 "})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert source.requests[0].url.params["q"] == "SMA & Co 1+1"
    body = response.json()
    assert body["data"][3] == {
        "npsn": "004004",
        "nama": "SMA Negeri 1 Contoh",
        "type": "SMA",
        "status": "NEGERI",
        "status_satuan": None,
        "merger": False,
        "wilayah": {
            "desa": "Asri",
            "kecamatan": "Kec. Melati",
            "kabupaten": "Kota Contoh",
            "provinsi": "Prov. Jawa Barat",
        },
        "alamat": "Jl. Empat",
    }
    assert body["data"][4]["merger"] is True
    assert body["data"][4]["status_satuan"] == "MERGER"
    assert body["data"][4]["alamat"] is None


def test_pagination_happens_after_filtering(make_client):
    params = {"q": "SMAN 1 CONTOH", "merger": "false", "limit": 2, "offset": 1}
    body = make_client().get("/v1/sekolah", params=params).json()
    assert [item["npsn"] for item in body["data"]] == ["10000002", "10000003"]
    assert body["meta"] == {
        "source_count": 5,
        "filtered_count": 4,
        "limit": 2,
        "offset": 1,
        "truncated": False,
        "suggestion": None,
    }


def test_truncated_when_source_is_full(make_client, source):
    html = fixture("search.html")
    start, end = html.index("<tr>\n"), html.index("\n</tbody>")
    row = html[start : html.index("</tr>\n", start) + 5]
    source.body = html[:start] + row * 100 + html[end:]
    source.body = source.body.replace("Ditemukan 5", "Ditemukan 100")
    assert make_client().get("/v1/sekolah?q=contoh").json()["meta"]["truncated"] is True


def test_empty_result_has_suggestion(make_client, source):
    source.body = fixture("search_empty.html")
    response = make_client().get("/v1/sekolah?q=SMAN 1 CNOTOH")
    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["meta"]["suggestion"] == "SMAN 1 Contoh"


@pytest.mark.parametrize(
    "query",
    ["", "?q=abc", "?q=%20%20abc%20%20", f"?q={'a' * 101}", "?q=contoh&limit=0",
     "?q=contoh&limit=101", "?q=contoh&offset=-1", "?q=contoh&match=mirip", "?q=contoh&merger=2"],
)  # fmt: skip
def test_invalid_parameters(make_client, source, query):
    response = make_client().get(f"/v1/sekolah{query}")
    assert response.status_code == 400
    assert code(response) == "INVALID_PARAMETER"
    assert source.requests == []


def test_detail(make_client, source):
    data = make_client().get("/v1/sekolah/10000003").json()["data"]
    assert source.requests[0].url.path == "/satpen/detail/10000003"
    assert data["identitas"]["npsn"] == "10000003"
    assert data["identitas"]["nama"] == "SMAN 1 CONTOH"
    assert data["identitas"]["npbp"] is None
    assert data["wilayah"]["rt_rw"] is None
    assert data["perizinan"]["url_file"].endswith("/contoh.pdf")
    assert data["akreditasi"][0]["program"] is None
    assert data["akreditasi"][0]["peringkat"] == "A"
    assert data["sarana"]["latency"] == "0"
    assert data["kontak"]["website"] == "http://https://example.com"
    assert data["lokasi"] == {"lintang": -6.2, "bujur": 106.8}
    assert data["tautan"]["ban_pdm"] == "https://ban-pdm.id/satuanpendidikan/10000003"


def test_detail_with_missing_data(make_client, source):
    html = fixture("detail.html")
    table = html[html.index('<table class="detail-table">') : html.index("</table>") + 8]
    source.body = (
        html.replace(table, '<div class="detail-note">Belum ada data akreditasi.</div>')
        .replace(
            "https://file.data.kemendikdasmen.go.id/sk-operasional/contoh.pdf",
            "https://vervalsp.data.kemendikdasmen.go.id",
        )
        .replace("-6.200000000000", ".000000000000")
        .replace("106.800000000000", ".000000000000")
    )
    data = make_client().get("/v1/sekolah/10000003").json()["data"]
    assert data["akreditasi"] == []
    assert data["perizinan"]["url_file"] is None
    assert data["lokasi"] == {"lintang": None, "bujur": None}


@pytest.mark.parametrize("npsn", ["a-b", "..%2Fcari", "1" * 21, "%20"])
def test_detail_rejects_unsafe_npsn(make_client, source, npsn):
    assert make_client().get(f"/v1/sekolah/{npsn}").status_code in (400, 404)
    assert source.requests == []


def test_detail_not_found(make_client, source):
    source.status, source.body = 404, "Data sekolah tidak ditemukan."
    response = make_client().get("/v1/sekolah/00000000")
    assert (response.status_code, code(response)) == (404, "NOT_FOUND")


@pytest.mark.parametrize(
    ("path", "change"),
    [
        ("/v1/sekolah?q=contoh", ("search-result-count", "x")),
        ("/v1/sekolah?q=contoh", ("search-table", "x")),
        ("/v1/sekolah?q=contoh", ("<th>NPSN</th>", "<th>Kode</th>")),
        ("/v1/sekolah?q=contoh", ("Ditemukan 5", "Ditemukan 6")),
        ("/v1/sekolah?q=contoh", ("search-school", "x")),
        ("/v1/sekolah?q=contoh", ("search-region", "x")),
        ("/v1/sekolah/10000003", ("detail-panel-contact", "x")),
        ("/v1/sekolah/10000003", (">NPSN<", ">Kode<")),
        ("/v1/sekolah/10000003", ("detail-value", "x")),
    ],
)
def test_changed_page_structure_is_an_error(make_client, source, path, change):
    source.body = fixture("search.html" if "?" in path else "detail.html").replace(*change)
    response = make_client().get(path)
    assert (response.status_code, code(response)) == (502, "UPSTREAM_CHANGED")


@pytest.mark.parametrize("status", [301, 403, 404, 500])
@pytest.mark.parametrize("path", ["/v1/sekolah?q=contoh", "/v1/sekolah/10000003"])
def test_unexpected_source_status(make_client, source, path, status):
    source.status, source.body = status, "galat"
    response = make_client().get(path)
    assert (response.status_code, code(response)) == (502, "UPSTREAM_ERROR")


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (httpx.ConnectError("x"), (502, "UPSTREAM_ERROR")),
        (httpx.ReadTimeout("x"), (504, "UPSTREAM_TIMEOUT")),
    ],
)
def test_connection_problems(make_client, source, error, expected):
    source.error = error
    response = make_client().get("/v1/sekolah?q=contoh")
    assert (response.status_code, code(response)) == expected


def test_other_routes(make_client):
    client = make_client()
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/").json()["docs"] == "/docs"
    assert client.get("/docs").status_code == 200
    assert code(client.get("/tidak-ada")) == "ROUTE_NOT_FOUND"
    assert code(client.post("/v1/sekolah")) == "METHOD_NOT_ALLOWED"


def test_openapi_documents_400_instead_of_422(make_client):
    responses = (
        make_client().get("/openapi.json").json()["paths"]["/v1/sekolah"]["get"]["responses"]
    )
    assert "400" in responses
    assert "422" not in responses
