# Rancangan API Wrapper Pencarian Sekolah

Status: diterapkan pada versi 1.1.0. Cara memakai ada di [API.md](API.md), cara memasang ada di [PEMASANGAN.md](PEMASANGAN.md).

## 1. Tujuan

Menyediakan data satuan pendidikan dari `referensi.data.kemendikdasmen.go.id` sebagai API JSON. Kode sumbernya terbuka, sehingga setiap orang bisa men-deploy sendiri di VPS, server sendiri, Docker, atau Vercel.

Data selalu diambil langsung dari sumber saat diminta, **tanpa cache**.

Proyek ini **tidak resmi** dan tidak berafiliasi dengan Kemendikdasmen.

Di luar cakupan versi pertama: mengunduh seluruh data, database permanen, dan tampilan web.

## 2. Perilaku situs sumber

Hasil pengamatan pada sejumlah kecil percobaan. Bisa berubah sewaktu-waktu.

| Hal | Temuan |
|---|---|
| Pencarian | `GET /satpen/cari?q=`, hasil berupa tabel HTML |
| Panjang kata kunci | 5 sampai 100 karakter |
| Batas hasil | 100 baris, tidak terlihat ada halaman berikutnya |
| Kolom | No, NPSN, Nama sekolah, Bentuk, Status, Wilayah |
| Status khusus | Label `MERGER` menempel pada kolom nama |
| Detail | `GET /satpen/detail/{NPSN}` |
| Tidak ditemukan | HTTP 404, teks "Data sekolah tidak ditemukan." (diuji dengan `ZZZ00000`) |
| Waktu respons | Sekitar 2 sampai 34 detik |
| Sinonim | `SMAN 1 BANDUNG` dan `SMA NEGERI 1 BANDUNG` memberi 76 hasil yang sama persis. Pasangan SMKN juga sama |
| Tanpa hasil | HTTP 200, "Belum ada hasil yang cocok.", kadang disertai saran ejaan |
| `robots.txt` | Tidak melarang halaman apa pun |
| Syarat penggunaan | **Belum diperiksa** |

Keanehan data yang harus ditangani:

- NPSN tidak selalu 8 digit (`044002`, bahkan `0`). Simpan sebagai teks.
- NPSN **tidak bisa dianggap unik**. Pencarian `99999999` menampilkan "Satuan Pendidikan Bukan Indonesia", sedangkan pencarian `TES 123` dan halaman detail menampilkan "TES 123" untuk kode yang sama.
- Ada data uji, misalnya "TES 123".
- Kolom bentuk bisa berisi nilai tak lazim seperti `sekolah_tutup`.
- Nama yang sama bisa dipakai sekolah berbeda (ada dua `SMAN 1 BANDUNG`).

## 3. Endpoint

### 3.1 `GET /v1/sekolah`

| Parameter | Nilai | Bawaan | Kegunaan |
|---|---|---|---|
| `q` | 5 sampai 100 karakter | wajib | Kata kunci, diteruskan apa adanya |
| `match` | `any`, `all`, `exact` | `any` | Cara mencocokkan nama |
| `sort` | `source`, `relevance` | `source` | Urutan hasil |
| `type` | `SD`, `SMP`, `SMA`, `SMK`, dll. | semua | Bentuk pendidikan |
| `status` | `negeri`, `swasta` | semua | Status sekolah |
| `merger` | `true`, `false` | `true` | `false` menyembunyikan sekolah berlabel merger |
| `provinsi` | teks | semua | Saring provinsi |
| `kabupaten` | teks | semua | Saring kabupaten/kota |
| `kecamatan` | teks | semua | Saring kecamatan |
| `limit` | 1 sampai 100 | 100 | Jumlah hasil |
| `offset` | 0 ke atas | 0 | Lewati sekian hasil |

Dengan `q` saja, isi dan urutan hasil sama dengan situs sumber.

Aturan:

- **Urutan proses:** ambil hasil sumber, saring, urutkan, baru terapkan `limit` dan `offset`.
- **Penyaringan** tidak membedakan huruf besar dan kecil. Wilayah boleh ditulis dengan atau tanpa awalan `Prov.` dan `Kec.`. `Kab.` dan `Kota` tetap dibedakan, dan nama tanpa awalan mencakup keduanya.
- **`match=all`:** semua kata di `q` ada pada nama sekolah.
- **`match=exact`:** nama sama persis setelah diseragamkan.
- **`sort=relevance`:** nama sama persis, lalu nama yang memuat semua kata, lalu sisanya. Di tiap kelompok, urutan sumber dipertahankan.
- **Penyeragaman** hanya dipakai untuk membandingkan nama: huruf kapital, spasi dirapikan, `SEKOLAH MENENGAH ATAS NEGERI` dan `SMA NEGERI` menjadi `SMAN`. Pola serupa untuk jenjang lain.
- **`merger=false`** hanya mengandalkan label sumber. Data uji tanpa label tetap muncul.

Contoh:

```
GET /v1/sekolah?q=SMAN 1 BANDUNG&match=exact&kabupaten=Kota Bandung
```

```json
{
  "data": [
    {
      "npsn": "20219271",
      "nama": "SMAN 1 BANDUNG",
      "type": "SMA",
      "status": "NEGERI",
      "status_satuan": null,
      "merger": false,
      "wilayah": {
        "desa": "Lebak Siliwangi",
        "kecamatan": "Kec. Coblong",
        "kabupaten": "Kota Bandung",
        "provinsi": "Prov. Jawa Barat"
      },
      "alamat": "JL. IR. H. JUANDA NO. 93 Bandung"
    }
  ],
  "meta": {
    "source_count": 76,
    "filtered_count": 1,
    "limit": 100,
    "offset": 0,
    "truncated": false,
    "suggestion": null
  }
}
```

`truncated: true` berarti sumber mengembalikan 100 baris, sehingga mungkin ada sekolah yang tidak ikut terambil. Penyaringan tidak bisa menjangkau baris tersebut.

### 3.2 `GET /v1/sekolah/{npsn}`

`npsn` hanya boleh huruf dan angka, maksimal 20 karakter.

Kelompok data:

| Kunci | Isi |
|---|---|
| `identitas` | nama, npsn, type, jenjang, status, status_satuan, keaktifan, kepemilikan, kementerian_pembina, badan_penyelenggara, npbp |
| `wilayah` | alamat, rt_rw, desa, kecamatan, kabupaten, provinsi, kode_pos |
| `perizinan` | nomor_sk, tmt_sk, tst_sk, tanggal_upload, url_file |
| `akreditasi` | daftar (boleh kosong): program, peringkat, tahun, nomor_sk, tanggal_sk, akhir_sk |
| `sarana` | luas tanah, internet, listrik |
| `kontak` | telepon, fax, email, website |
| `lokasi` | lintang, bujur |
| `tautan` | profil sekolah, BAN-PDM, halaman sumber |

Format nilai:

- `-` atau kosong menjadi `null`.
- Koordinat menjadi `null` bila lintang dan bujur sama-sama nol.
- Nilai lain **tidak dikoreksi**. Contoh, website `http://https://...` dikirim apa adanya.
- Tanggal dikirim seperti di sumber (`3 September 2012`).

### 3.3 `GET /health`

Menandakan API berjalan, tanpa memanggil situs sumber. Tidak memerlukan key dan tidak dikenai rate limit maupun whitelist.

## 4. Penanganan galat

| Kode | Kondisi |
|---|---|
| 400 | Parameter tidak valid |
| 401 | API key salah atau tidak ada (mode `key`) |
| 403 | IP tidak ada di whitelist |
| 429 | Rate limit terlampaui, disertai header `Retry-After` |
| 404 | Sekolah tidak ditemukan |
| 502 | Sumber galat, atau struktur HTML tidak dikenali |
| 503 | Konfigurasi server belum benar |
| 504 | Sumber melewati batas waktu |

Bentuknya seragam:

```json
{ "error": { "code": "UPSTREAM_TIMEOUT", "message": "Situs sumber tidak merespons." } }
```

Pencarian tanpa hasil mengembalikan 200 dengan `data: []`. Struktur halaman yang tidak dikenali **tidak boleh** dianggap sebagai hasil kosong.

## 5. Akses dan pembatasan

Semua respons data memakai `Cache-Control: no-store`.

### 5.1 Mode akses

- `AUTH_MODE=key` (bawaan) atau `public`.
- `API_KEYS` berisi pasangan `nama:key`, dipisah koma. Satu key atau banyak key memakai format yang sama.
- Key dikirim lewat header `X-API-Key`, tidak lewat URL, dan tidak ditulis ke log. Yang dicatat hanya namanya.
- Mode `key` dengan `API_KEYS` kosong, atau konfigurasi lain yang salah, menolak semua permintaan data dengan 503.
- Key dibuat acak, minimal 32 karakter.

### 5.2 Rate limit

- Satu batas untuk semua: `RATE_LIMIT` permintaan per `RATE_LIMIT_WINDOW` detik.
- **Setiap API key punya hitungan sendiri**, sehingga pemakaian satu key tidak mengurangi jatah key lain. Pada mode publik, hitungan dipisah per IP (IPv6 per blok /64).
- `RATE_LIMIT=0` berarti tanpa batas.
- Hitungan disimpan di memori (tanpa Redis). Akibatnya:
  - Server atau Docker dengan satu proses: akurat, tetapi kembali nol saat restart.
  - Beberapa worker atau replika: tiap proses menghitung sendiri, sehingga batas efektif bisa berlipat.
  - Vercel: hanya perkiraan. Untuk batas tegas, tambahkan aturan Vercel WAF.

### 5.3 Whitelist IP

- `ALLOWED_IPS` berisi IP atau CIDR. Kosong berarti semua IP.
- Kalau whitelist dan API key sama-sama aktif, keduanya harus lolos.
- `TRUST_PROXY=false` (bawaan): IP diambil dari koneksi langsung.
- `TRUST_PROXY=true`: IP diambil dari alamat paling kanan pada `X-Forwarded-For`, yaitu yang ditulis proxy terdekat. Hanya aman kalau proxy menimpa header dari klien dan aplikasi tidak bisa diakses tanpa melewati proxy. Di Vercel otomatis aktif, di belakang reverse proxy perlu diaktifkan sendiri.

### 5.4 CORS

- `CORS_ORIGINS` berisi alamat situs, atau `*`. Kosong (bawaan) berarti CORS mati.
- Permintaan preflight dijawab tanpa API key dan tidak mengurangi jatah rate limit.
- Hanya metode `GET` dan header `X-API-Key` yang diizinkan. Cookie tidak dipakai.
- CORS tidak menggantikan API key maupun whitelist IP.

## 6. Konfigurasi

| Environment variable | Bawaan | Kegunaan |
|---|---|---|
| `AUTH_MODE` | `key` | `key` atau `public` |
| `API_KEYS` | kosong | `web:xxxx,mobile:yyyy` |
| `RATE_LIMIT` | `30` | Permintaan per jendela, `0` = tanpa batas |
| `RATE_LIMIT_WINDOW` | `60` | Detik |
| `ALLOWED_IPS` | kosong | IP atau CIDR, dipisah koma |
| `TRUST_PROXY` | `false`, di Vercel `true` | Percayai header IP dari proxy |
| `CORS_ORIGINS` | kosong | Situs yang diizinkan, dipisah koma, atau `*` |
| `UPSTREAM_TIMEOUT` | `60` | Detik |

Di server sendiri, nilai diisi lewat berkas `.env` yang tidak ikut masuk repositori. Repositori menyediakan `.env.example`.

## 7. Teknologi dan struktur

Python, FastAPI, `httpx`, `selectolax`, Pydantic. Satu basis kode untuk semua cara deploy (lihat bagian 8).

```
app/
  main.py       endpoint dan penanganan galat
  client.py     mengambil halaman sumber
  parser.py     HTML menjadi data
  search.py     penyeragaman, penyaringan, urutan
  security.py   API key, rate limit, whitelist IP
  models.py     bentuk respons
  config.py     environment variable
  errors.py     galat dengan bentuk seragam
tests/
  fixtures/     HTML buatan yang meniru struktur sumber
deploy/         layanan systemd
docs/           dokumentasi
vercel.json
Dockerfile
docker-compose.yml
.env.example
README.md
LICENSE         MIT (hanya untuk kode, bukan data)
```

Repositori tidak memuat data hasil pengambilan.

## 8. Cara deploy

| Cara | Menjalankan | Catatan |
|---|---|---|
| VPS atau server sendiri | `uvicorn` sebagai layanan `systemd` | Perlu Python |
| Docker | `Dockerfile` atau `docker compose` | Paling mudah dipindahkan |
| Vercel | Hubungkan repositori, isi env | Region `sin1`, rate limit hanya perkiraan |

Untuk server dan Docker:

- Pasang reverse proxy (Caddy atau Nginx) dengan HTTPS, supaya API key tidak terkirim tanpa enkripsi.
- Jalankan satu worker agar rate limit akurat.
- Buka port aplikasi hanya untuk reverse proxy.
- Batas waktu di proxy harus lebih panjang dari `UPSTREAM_TIMEOUT`.

## 9. Belum diketahui

- Apakah server Vercel atau VPS tertentu bisa mengakses situs sumber.
- Label status selain `MERGER`. Label lain tetap dikirim lewat `status_satuan`.
- Syarat penggunaan data dari situs sumber.
