"""Membentuk respons JSON."""

from pydantic import BaseModel, Field


class WilayahRingkas(BaseModel):
    desa: str | None
    kecamatan: str | None
    kabupaten: str | None
    provinsi: str | None


class SekolahRingkas(BaseModel):
    npsn: str
    nama: str
    type: str | None = Field(description="Bentuk pendidikan, misalnya SMA")
    status: str | None = Field(description="NEGERI atau SWASTA")
    status_satuan: str | None = Field(description="Label status khusus, misalnya MERGER")
    merger: bool
    wilayah: WilayahRingkas
    alamat: str | None


class Meta(BaseModel):
    source_count: int = Field(description="Jumlah baris dari situs sumber")
    filtered_count: int = Field(description="Jumlah setelah disaring, sebelum limit dan offset")
    limit: int
    offset: int
    truncated: bool = Field(description="true bila sumber mencapai batas 100 baris")
    suggestion: str | None = Field(description="Saran ejaan dari situs sumber")


class HasilPencarian(BaseModel):
    data: list[SekolahRingkas]
    meta: Meta


class Identitas(BaseModel):
    npsn: str
    nama: str
    type: str | None
    jenjang: str | None
    status: str | None
    status_satuan: str | None
    keaktifan: str | None
    kepemilikan: str | None
    kementerian_pembina: str | None
    badan_penyelenggara: str | None
    npbp: str | None


class Wilayah(BaseModel):
    alamat: str | None
    rt_rw: str | None
    desa: str | None
    kecamatan: str | None
    kabupaten: str | None
    provinsi: str | None
    kode_pos: str | None


class Perizinan(BaseModel):
    nomor_sk: str | None
    tmt_sk: str | None
    tst_sk: str | None
    tanggal_upload: str | None
    url_file: str | None


class Akreditasi(BaseModel):
    program: str | None
    peringkat: str | None
    tahun: str | None
    nomor_sk: str | None
    tanggal_sk: str | None
    akhir_sk: str | None


class Sarana(BaseModel):
    luas_tanah: str | None
    luas_lahan_tersedia: str | None
    akses_internet_1: str | None
    akses_internet_2: str | None
    provider_internet: str | None
    bandwidth: str | None
    bandwidth_upload: str | None
    bandwidth_download: str | None
    latency: str | None
    sumber_listrik: str | None
    daya_listrik: str | None
    kontinuitas_listrik: str | None


class Kontak(BaseModel):
    telepon: str | None
    fax: str | None
    email: str | None
    website: str | None


class Lokasi(BaseModel):
    lintang: float | None
    bujur: float | None


class Tautan(BaseModel):
    sumber: str
    profil_sekolah: str | None
    ban_pdm: str | None


class SekolahDetail(BaseModel):
    identitas: Identitas
    wilayah: Wilayah
    perizinan: Perizinan
    akreditasi: list[Akreditasi]
    sarana: Sarana
    kontak: Kontak
    lokasi: Lokasi
    tautan: Tautan


class HasilDetail(BaseModel):
    data: SekolahDetail


class IsiGalat(BaseModel):
    code: str
    message: str


class Galat(BaseModel):
    error: IsiGalat
