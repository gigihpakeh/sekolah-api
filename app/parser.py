"""Mengubah HTML web kemdikbud menjadi data.

Kalau data tidak ditemukan akan memberi response error.
"""

import logging
import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser, LexborNode

from . import models
from .client import BASE_URL
from .errors import ApiError, upstream_changed

logger = logging.getLogger("sekolah_api")

SEARCH_COLUMNS = ["No.", "NPSN", "Nama sekolah", "Bentuk", "Status", "Wilayah"]
ACCREDITATION_COLUMNS = [
    "Program/Jurusan", "Akreditasi", "Tahun", "SK Penetapan", "Tanggal SK", "Akhir SK",
]


@dataclass
class SearchPage:
    schools: list[models.SekolahRingkas]
    suggestion: str | None


def _text(node: LexborNode | None) -> str:
    if node is None:
        return ""
    return " ".join(node.text().replace("↗", " ").split())


def _value(node: LexborNode | None) -> str | None:
    text = _text(node)
    return None if text in ("", "-") else text


def _columns(table: LexborNode) -> list[str]:
    return [_text(th) for th in table.css("thead th")]


# --- Endpoint Search


def parse_search(html: str) -> SearchPage:
    tree = LexborHTMLParser(html)
    count_node = tree.css_first(".search-result-count")
    if count_node is None:
        alert = _text(tree.css_first(".search-alert"))
        if alert:
            raise ApiError(400, "QUERY_REJECTED", f"Ditolak situs sumber: {alert}")
        raise upstream_changed("jumlah hasil tidak ada")

    suggestion = next(
        (
            _value(link)
            for link in tree.css("p.search-help a")
            if "/satpen/cari" in (link.attributes.get("href") or "")
        ),
        None,
    )

    table = tree.css_first("table.search-table")
    if table is None:
        if tree.css_first(".search-empty") is None:
            raise upstream_changed("tabel hasil tidak ada")
        return SearchPage([], suggestion)

    if _columns(table) != SEARCH_COLUMNS:
        raise upstream_changed("kolom tabel hasil berubah")
    schools = [_search_row(row) for row in table.css("tbody tr")]
    count = re.search(r"\d+", _text(count_node))
    if count is None or int(count.group()) != len(schools):
        raise upstream_changed("jumlah hasil tidak sama dengan isi tabel")
    return SearchPage(schools, suggestion)


def _search_row(row: LexborNode) -> models.SekolahRingkas:
    cells = row.css("td")
    if len(cells) != len(SEARCH_COLUMNS):
        raise upstream_changed("jumlah kolom pada baris hasil berubah")
    npsn, name = _text(cells[1]), _text(cells[2].css_first("a.search-school"))
    if not npsn or not name:
        raise upstream_changed("NPSN atau nama sekolah tidak ada")

    labels = [text for text in map(_text, cells[2].css(".search-status")) if text]

    lines = cells[5].css(".search-region")
    parts = [part.strip() for part in _text(lines[0]).split("·")] if lines else []
    if len(parts) != 4:
        raise upstream_changed("format wilayah berubah")
    desa, kecamatan, kabupaten, provinsi = (None if p in ("", "-") else p for p in parts)

    return models.SekolahRingkas(
        npsn=npsn,
        nama=name,
        type=_value(cells[3]),
        status=_value(cells[4]),
        status_satuan=", ".join(labels) or None,
        merger=any("MERGER" in label.upper() for label in labels),
        wilayah=models.WilayahRingkas(
            desa=desa, kecamatan=kecamatan, kabupaten=kabupaten, provinsi=provinsi
        ),
        alamat=_value(lines[1]) if len(lines) > 1 else None,
    )


# --- Endpoint Detail Sekolah


class _Panel:
    """Pasangan label dan nilai pada satu tab halaman detail."""

    def __init__(self, tree: LexborHTMLParser, name: str):
        self.name = name
        node = tree.css_first(f"#detail-panel-{name}")
        if node is None:
            raise upstream_changed(f"bagian {name} tidak ada")
        self._fields: dict[str, LexborNode] = {}
        for row in node.css(".detail-row"):
            value = row.css_first(".detail-value")
            if value is not None:
                self._fields[_text(row.css_first(".detail-label"))] = value
        if not self._fields:
            raise upstream_changed(f"bagian {name} kosong")

    def node(self, label: str) -> LexborNode | None:
        node = self._fields.get(label)
        if node is None:
            logger.warning("Label '%s' tidak ada di bagian %s", label, self.name)
        return node

    def get(self, label: str) -> str | None:
        return _value(self.node(label))

    def required(self, label: str) -> str:
        value = self.get(label)
        if value is None:
            raise upstream_changed(f"{label} tidak ada")
        return value

    def link(self, label: str) -> str | None:
        node = self.node(label)
        return _href(node.css_first("a")) if node is not None else None


def _href(node: LexborNode | None) -> str | None:
    href = (node.attributes.get("href") or "").strip() if node is not None else ""
    return href if href.startswith(("https://", "http://")) else None


def _location(panel: _Panel) -> models.Lokasi:
    try:
        latitude = float(panel.get("Lintang") or 0)
        longitude = float(panel.get("Bujur") or 0)
    except ValueError:
        latitude = longitude = 0.0
    if latitude == 0 and longitude == 0:
        return models.Lokasi(lintang=None, bujur=None)
    return models.Lokasi(lintang=latitude, bujur=longitude)


def _accreditation(tree: LexborHTMLParser) -> tuple[list[models.Akreditasi], str | None]:
    table = tree.css_first("#detail-panel-docs table.detail-table")
    if table is None:
        return [], None
    if _columns(table) != ACCREDITATION_COLUMNS:
        raise upstream_changed("kolom akreditasi berubah")
    items, url = [], None
    for row in table.css("tbody tr"):
        cells = row.css("td")
        if len(cells) != len(ACCREDITATION_COLUMNS):
            raise upstream_changed("jumlah kolom akreditasi berubah")
        badge = cells[1].css_first("a.accreditation-badge")
        url = url or _href(badge)
        items.append(
            models.Akreditasi(
                program=_value(cells[0]),
                peringkat=_value(badge if badge is not None else cells[1]),
                tahun=_value(cells[2]),
                nomor_sk=_value(cells[3]),
                tanggal_sk=_value(cells[4]),
                akhir_sk=_value(cells[5]),
            )
        )
    return items, url


def parse_detail(html: str) -> models.SekolahDetail:
    tree = LexborHTMLParser(html)
    identity, docs = _Panel(tree, "identity"), _Panel(tree, "docs")
    facilities, contact = _Panel(tree, "facilities"), _Panel(tree, "contact")
    accreditation, ban_pdm = _accreditation(tree)

    sk_url = docs.link("File SK Operasional")
    if sk_url and "vervalsp." in sk_url:
        sk_url = None

    npsn = identity.required("NPSN")
    return models.SekolahDetail(
        identitas=models.Identitas(
            npsn=npsn,
            nama=identity.required("Nama"),
            type=identity.get("Bentuk Pendidikan"),
            jenjang=identity.get("Jenjang Pendidikan"),
            status=identity.get("Status Sekolah"),
            status_satuan=identity.get("Status Satuan Pendidikan ODS"),
            keaktifan=identity.get("Indikator Keaktifan ODS"),
            kepemilikan=identity.get("Status Kepemilikan"),
            kementerian_pembina=identity.get("Kementerian Pembina"),
            badan_penyelenggara=identity.get("Badan Penyelenggara"),
            npbp=identity.get("NPBP"),
        ),
        wilayah=models.Wilayah(
            alamat=identity.get("Alamat"),
            rt_rw=identity.get("RT/RW"),
            desa=identity.get("Desa/Kelurahan"),
            kecamatan=identity.get("Kecamatan"),
            kabupaten=identity.get("Kabupaten/Kota"),
            provinsi=identity.get("Provinsi"),
            kode_pos=identity.get("Kode Pos"),
        ),
        perizinan=models.Perizinan(
            nomor_sk=docs.get("Nomor SK Izin Operasional"),
            tmt_sk=docs.get("TMT SK Operasional"),
            tst_sk=docs.get("TST SK Operasional"),
            tanggal_upload=docs.get("Tanggal Upload SK"),
            url_file=sk_url,
        ),
        akreditasi=accreditation,
        sarana=models.Sarana(
            luas_tanah=facilities.get("Luas Tanah"),
            luas_lahan_tersedia=facilities.get("Luas Lahan Tersedia"),
            akses_internet_1=facilities.get("Akses Internet 1"),
            akses_internet_2=facilities.get("Akses Internet 2"),
            provider_internet=facilities.get("Provider Internet"),
            bandwidth=facilities.get("Bandwidth"),
            bandwidth_upload=facilities.get("Bandwidth Upload"),
            bandwidth_download=facilities.get("Bandwidth Download"),
            latency=facilities.get("Latency"),
            sumber_listrik=facilities.get("Sumber Listrik"),
            daya_listrik=facilities.get("Daya Listrik"),
            kontinuitas_listrik=facilities.get("Kontinuitas Listrik"),
        ),
        kontak=models.Kontak(
            telepon=contact.get("Telepon"),
            fax=contact.get("Fax"),
            email=contact.get("Email"),
            website=contact.get("Website"),
        ),
        lokasi=_location(_Panel(tree, "map")),
        tautan=models.Tautan(
            sumber=f"{BASE_URL}/satpen/detail/{npsn}",
            profil_sekolah=identity.link("NPSN"),
            ban_pdm=ban_pdm,
        ),
    )
