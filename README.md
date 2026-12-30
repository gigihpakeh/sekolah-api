# Sekolah API


![Logo](https://referensi.data.kemendikdasmen.go.id/assets/logo-header.webp)

API JSON untuk mencari data sekolah di Indonesia. Data diambil langsung dari [Data Referensi Kemendikdasmen](https://referensi.data.kemendikdasmen.go.id) secara realtime, tanpa cache.

> **Proyek tidak resmi.** Tidak berafiliasi dengan Kemendikdasmen. Data sepenuhnya milik sumbernya, dan pemakai bertanggung jawab atas penggunaannya, termasuk memeriksa ketentuan situs sumber.

Yang bisa dilakukan:

- Mencari sekolah berdasarkan nama, NPSN, atau wilayah
- Mencocokkan nama sama persis dan mengurutkan berdasarkan relevansi
- Menyaring berdasarkan jenis, status, wilayah, dan merger
- Melihat detail satu sekolah: akreditasi, perizinan, sarana, kontak, lokasi
- Dijalankan untuk publik atau privat, dengan satu atau banyak API key
- Membatasi jumlah permintaan dan alamat IP

## Mulai cepat dengan Vercel

Cocok untuk pemula, tanpa perlu server.

1. **Fork** repositori ini ke akun GitHub Anda.
2. Masuk ke [vercel.com/new](https://vercel.com/new) dan impor hasil fork tersebut.
3. Di bagian **Environment Variables**, tambahkan:

   | Name | Value |
   |---|---|
   | `API_KEYS` | `web:` diikuti minimal 32 huruf dan angka acak |

   Teks acaknya bisa dibuat dengan pengelola kata sandi, atau perintah `openssl rand -hex 32`.
4. Klik **Deploy**.
5. Buka `https://NAMA-PROYEK.vercel.app/health`. Jika muncul `{"status":"ok"}`, API sudah siap.

Ingin tanpa API key? Isi `AUTH_MODE` dengan `public` sebagai pengganti `API_KEYS`.

Untuk Docker, VPS, atau komputer sendiri, lihat [panduan pemasangan](docs/PEMASANGAN.md).

## Contoh pemakaian

```bash
curl -G "https://NAMA-PROYEK.vercel.app/v1/sekolah" \
  -H "X-API-Key: KEY_ANDA" \
  --data-urlencode "q=SMAN 1 BANDUNG" \
  --data-urlencode "match=exact" \
  --data-urlencode "kabupaten=Kota Bandung"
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

Header `X-API-Key` hanya berisi key-nya, **tanpa** nama. Untuk `API_KEYS=web:abc...`, kirim `abc...`.

| Endpoint | Kegunaan |
|---|---|
| `GET /v1/sekolah?q=` | Mencari sekolah |
| `GET /v1/sekolah/{npsn}` | Detail satu sekolah |
| `GET /health` | Memeriksa apakah API siap |
| `GET /docs` | Dokumentasi interaktif, bisa langsung dicoba |

Semua parameter dan kode galat dijelaskan di [dokumentasi API](docs/API.md).

## Konfigurasi

| Environment variable | Bawaan | Kegunaan |
|---|---|---|
| `AUTH_MODE` | `key` | `key` (privat) atau `public` |
| `API_KEYS` | kosong | `nama:key`, dipisah koma bila lebih dari satu |
| `RATE_LIMIT` | `30` | Permintaan per jendela waktu, `0` = tanpa batas |
| `RATE_LIMIT_WINDOW` | `60` | Panjang jendela waktu dalam detik |
| `ALLOWED_IPS` | kosong | IP atau CIDR yang diizinkan, kosong = semua |
| `TRUST_PROXY` | `false` (di Vercel `true`) | Baca IP pemanggil dari reverse proxy |
| `CORS_ORIGINS` | kosong | Situs yang boleh memanggil dari browser, dipisah koma, `*` = semua |
| `UPSTREAM_TIMEOUT` | `60` | Batas waktu menunggu situs sumber dalam detik |

Tiga pola yang umum:

```bash
# Publik
AUTH_MODE=public

# Privat, satu key
API_KEYS=web:KEY_PERTAMA

# Privat, banyak key. Jatah rate limit tiap key terpisah.
API_KEYS=web:KEY_PERTAMA,mobile:KEY_KEDUA
```

Jika konfigurasi salah atau `API_KEYS` lupa diisi, API menolak semua permintaan data, dan `/health` menjelaskan sebabnya.

## Batasan

- **Maksimal 100 hasil per pencarian**, sesuai batas situs sumber. Penyaringan hanya bekerja pada 100 baris itu. Bila `truncated` bernilai `true`, gunakan kata kunci yang lebih spesifik.
- **Kecepatan mengikuti situs sumber**, umumnya beberapa detik. Kata kunci yang luas bisa jauh lebih lama.
- **Bergantung pada tampilan situs sumber.** Jika strukturnya berubah, API membalas galat `UPSTREAM_CHANGED` sampai kodenya diperbarui.
- **Rate limit dihitung di memori.** Akurat pada satu proses, tetapi hanya perkiraan di Vercel.
- **Key di kode browser bisa dilihat siapa saja.** Bila API privat, panggil dari sisi server. Pemanggilan langsung dari browser perlu diizinkan lewat [`CORS_ORIGINS`](docs/API.md#pemanggilan-dari-browser-cors).

Mohon gunakan sewajarnya. Setiap permintaan diteruskan ke situs layanan publik.

## Pengembangan

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
ruff check .
```

Tes memakai HTML buatan berisi sekolah fiktif, sehingga tidak memanggil situs sumber. Struktur kode dan alasan di baliknya ada di [rancangan](docs/RANCANGAN.md).

## Lisensi

[MIT](LICENSE), berlaku untuk kode, bukan untuk data yang diambil dari situs sumber.
