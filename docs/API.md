# Dokumentasi API

Dokumentasi interaktif tersedia di `/docs` pada API yang sudah berjalan.

## Autentikasi

Pada `AUTH_MODE=key`, kirim key lewat header:

```
X-API-Key: KEY_ANDA
```

Key di URL tidak diterima. Pada `AUTH_MODE=public`, header ini tidak diperlukan.

## `GET /v1/sekolah`

| Parameter | Nilai | Bawaan | Kegunaan |
|---|---|---|---|
| `q` | 5 sampai 100 karakter | wajib | Nama sekolah, NPSN, atau wilayah |
| `match` | `any`, `all`, `exact` | `any` | Cara mencocokkan nama |
| `sort` | `source`, `relevance` | `source` | Urutan hasil |
| `type` | `SD`, `SMP`, `SMA`, `SMK`, dll. | semua | Bentuk pendidikan |
| `status` | `negeri`, `swasta` | semua | Status sekolah |
| `merger` | `true`, `false` | `true` | `false` menyembunyikan sekolah berlabel merger |
| `provinsi` | teks | semua | Contoh: `Jawa Barat` |
| `kabupaten` | teks | semua | Contoh: `Kota Bandung` |
| `kecamatan` | teks | semua | Contoh: `Coblong` |
| `limit` | 1 sampai 100 | `100` | Jumlah hasil |
| `offset` | 0 ke atas | `0` | Lewati sekian hasil |

Dengan `q` saja, isi dan urutannya sama dengan situs sumber.

**`match`**

- `any`: semua hasil dari situs sumber
- `all`: nama sekolah memuat semua kata pada `q`
- `exact`: nama sekolah sama persis dengan `q`

Saat membandingkan nama, huruf besar, tanda baca, dan singkatan disamakan. `SMAN 1`, `SMA Negeri 1`, dan `Sekolah Menengah Atas Negeri 1` dianggap sama.

**`sort=relevance`** menaruh nama yang sama persis di atas, lalu nama yang memuat semua kata, lalu sisanya.

**Wilayah** tidak membedakan huruf besar. Awalan `Prov.` dan `Kec.` boleh dihilangkan. Untuk `kabupaten`, `Kota Bandung` dan `Kab. Bandung` dibedakan, sedangkan `Bandung` saja mencakup keduanya.

**`merger=false`** mengandalkan label dari situs sumber. Data uji yang tidak berlabel tetap bisa muncul.

### Isi `meta`

| Kunci | Arti |
|---|---|
| `source_count` | Jumlah baris dari situs sumber |
| `filtered_count` | Jumlah setelah disaring, sebelum `limit` dan `offset` |
| `truncated` | `true` bila sumber mencapai batas 100 baris, sehingga mungkin ada sekolah yang tidak terambil |
| `suggestion` | Saran ejaan dari situs sumber, atau `null` |

### Contoh

```
/v1/sekolah?q=SMAN 1 BANDUNG
/v1/sekolah?q=SMAN 1 BANDUNG&match=exact&kabupaten=Kota Bandung
/v1/sekolah?q=SMAN 1 BANDUNG&sort=relevance&limit=5
/v1/sekolah?q=COBLONG BANDUNG&type=SD&status=negeri&merger=false
```

Spasi di URL perlu ditulis `%20` atau `+`. Kebanyakan pustaka HTTP melakukannya otomatis.

## `GET /v1/sekolah/{npsn}`

`npsn` berupa huruf dan angka, maksimal 20 karakter. Perlakukan sebagai teks karena bisa diawali nol, misalnya `044002`.

Hasilnya ada di dalam `data`:

| Kunci | Isi |
|---|---|
| `identitas` | `npsn`, `nama`, `type`, `jenjang`, `status`, `status_satuan`, `keaktifan`, `kepemilikan`, `kementerian_pembina`, `badan_penyelenggara`, `npbp` |
| `wilayah` | `alamat`, `rt_rw`, `desa`, `kecamatan`, `kabupaten`, `provinsi`, `kode_pos` |
| `perizinan` | `nomor_sk`, `tmt_sk`, `tst_sk`, `tanggal_upload`, `url_file` |
| `akreditasi` | Daftar, bisa kosong: `program`, `peringkat`, `tahun`, `nomor_sk`, `tanggal_sk`, `akhir_sk` |
| `sarana` | `luas_tanah`, `luas_lahan_tersedia`, `akses_internet_1`, `akses_internet_2`, `provider_internet`, `bandwidth`, `bandwidth_upload`, `bandwidth_download`, `latency`, `sumber_listrik`, `daya_listrik`, `kontinuitas_listrik` |
| `kontak` | `telepon`, `fax`, `email`, `website` |
| `lokasi` | `lintang`, `bujur` |
| `tautan` | `sumber`, `profil_sekolah`, `ban_pdm` |

Tentang nilainya:

- Data kosong menjadi `null`, termasuk koordinat yang diisi nol oleh sumber.
- Nilai lain tidak dikoreksi. Tanggal, satuan, bahkan alamat website yang salah tulis dikirim seperti di sumber.
- NPSN tidak selalu unik di situs sumber. Pada kasus langka, hasil pencarian dan detail bisa menunjukkan sekolah berbeda untuk kode yang sama.

## Pemanggilan dari browser (CORS)

Secara bawaan, halaman web di domain lain tidak bisa memanggil API ini dari browser. Izinkan lewat `CORS_ORIGINS`:

| Nilai | Arti |
|---|---|
| kosong | Tidak ada situs yang diizinkan |
| `https://example.com,http://localhost:3000` | Hanya situs yang tercantum |
| `*` | Semua situs, cocok untuk `AUTH_MODE=public` |

Tulis alamat lengkap dengan `http://` atau `https://`, tanpa path. `https://example.com` dan `https://www.example.com` dianggap berbeda.

CORS **bukan pengaman API**. Aturan ini hanya dipatuhi browser, sehingga `curl` atau server lain tetap bisa memanggil. Untuk membatasi akses, pakai API key atau `ALLOWED_IPS`. Key yang ditaruh di kode browser juga bisa dilihat pengunjung, jadi untuk API privat lebih aman memanggil lewat server Anda sendiri.

## Rate limit

Bila aktif, setiap respons yang berhasil memuat:

| Header | Arti |
|---|---|
| `X-RateLimit-Limit` | Batas permintaan per jendela waktu |
| `X-RateLimit-Remaining` | Sisa jatah |
| `X-RateLimit-Reset` | Detik sampai jatah diisi ulang |

Hitungan dipisah untuk setiap API key. Pada mode publik, hitungan dipisah per IP (IPv6 per blok /64).

## Galat

```json
{ "error": { "code": "RATE_LIMITED", "message": "Batas permintaan terlampaui. Coba lagi dalam 42 detik." } }
```

| HTTP | `code` | Arti |
|---|---|---|
| 400 | `INVALID_PARAMETER` | Parameter salah atau kurang |
| 400 | `QUERY_REJECTED` | Kata kunci ditolak situs sumber |
| 401 | `INVALID_API_KEY` | API key tidak ada atau salah |
| 403 | `IP_NOT_ALLOWED` | IP tidak ada di `ALLOWED_IPS` |
| 404 | `NOT_FOUND` | Sekolah tidak ditemukan |
| 404 | `ROUTE_NOT_FOUND` | Alamat API salah |
| 405 | `METHOD_NOT_ALLOWED` | Hanya `GET` yang didukung |
| 429 | `RATE_LIMITED` | Batas terlampaui, lihat header `Retry-After` |
| 500 | `INTERNAL_ERROR` | Galat di dalam API |
| 502 | `UPSTREAM_ERROR` | Situs sumber tidak bisa dihubungi atau membalas galat |
| 502 | `UPSTREAM_CHANGED` | Struktur situs sumber berubah, kode perlu diperbarui |
| 503 | `CONFIG_ERROR` | Environment variable belum benar |
| 504 | `UPSTREAM_TIMEOUT` | Situs sumber terlalu lama merespons |

Pencarian tanpa hasil bukan galat. Balasannya HTTP 200 dengan `data` kosong.

## Contoh kode

JavaScript (Node.js):

```js
const params = new URLSearchParams({ q: "SMAN 1 BANDUNG", match: "exact" });
const response = await fetch(`https://NAMA-PROYEK.vercel.app/v1/sekolah?${params}`, {
  headers: { "X-API-Key": process.env.SEKOLAH_API_KEY },
});
const body = await response.json();
if (!response.ok) throw new Error(body.error.message);
console.log(body.data);
```

Python:

```python
import os

import httpx

response = httpx.get(
    "https://NAMA-PROYEK.vercel.app/v1/sekolah",
    params={"q": "SMAN 1 BANDUNG", "match": "exact"},
    headers={"X-API-Key": os.environ["SEKOLAH_API_KEY"]},
    timeout=70,
)
response.raise_for_status()
print(response.json()["data"])
```
