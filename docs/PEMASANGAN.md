# Panduan pemasangan

| Cara | Cocok untuk | Rate limit |
|---|---|---|
| [Vercel](#vercel) | Pemula, tanpa server | Perkiraan |
| [Docker](#docker) | VPS atau server dengan Docker | Akurat |
| [Tanpa Docker](#vps-tanpa-docker) | VPS dengan Python dan systemd | Akurat |
| [Komputer sendiri](#komputer-sendiri) | Mencoba dan mengembangkan | Akurat |

## Membuat API key

Setiap key minimal 32 karakter acak. Pilih salah satu:

```bash
openssl rand -hex 32
python -c "import secrets; print(secrets.token_hex(32))"
```

Beri nama, lalu gabungkan menjadi `nama:key`. Pisahkan dengan koma bila lebih dari satu:

```
API_KEYS=web:KEY_PERTAMA,mobile:KEY_KEDUA
```

Untuk mencabut satu key, hapus bagiannya lalu jalankan ulang API. Key lain tidak terpengaruh.

## Vercel

1. Fork repositori ini, lalu impor di [vercel.com/new](https://vercel.com/new).
2. Tambahkan environment variable `API_KEYS`, atau `AUTH_MODE` = `public`.
3. Klik **Deploy**, lalu buka `/health` pada domain produksi.

Tidak perlu mengubah pengaturan build. Region Singapura (`sin1`) sudah ditetapkan di `vercel.json`.

Yang perlu diketahui:

- **Perubahan environment variable baru berlaku setelah deploy ulang**: menu **Deployments**, pilih yang terbaru, lalu **Redeploy**.
- **Tandai `API_KEYS` sebagai Sensitive** agar nilainya tidak bisa dibaca lagi di dashboard.
- **Gunakan domain produksi.** Alamat preview bisa meminta login Vercel.
- **Rate limit hanya perkiraan**, karena Vercel dapat menjalankan beberapa instance yang menghitung sendiri-sendiri. Untuk batas yang tegas, tambahkan aturan rate limit di Vercel Firewall.
- Paket Hobby ditujukan untuk pemakaian nonkomersial.

## Docker

```bash
git clone https://github.com/gigihpakeh/sekolah-api.git
cd sekolah-api
cp .env.example .env
nano .env                      # isi API_KEYS
docker compose up -d --build
curl http://127.0.0.1:8000/health
```

API hanya bisa diakses dari server itu sendiri. Untuk membukanya ke internet, pasang [reverse proxy](#reverse-proxy-dan-https).

| Keperluan | Perintah |
|---|---|
| Melihat log | `docker compose logs -f` |
| Menerapkan perubahan `.env` | `docker compose up -d` |
| Memperbarui versi | `git pull && docker compose up -d --build` |
| Menghentikan | `docker compose down` |

Jangan menambah replika atau worker, karena masing-masing akan menghitung rate limit sendiri.

## VPS tanpa Docker

Memerlukan Python 3.12 atau lebih baru dan systemd.

```bash
sudo git clone https://github.com/gigihpakeh/sekolah-api.git /opt/sekolah-api
cd /opt/sekolah-api
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r requirements.txt
sudo cp .env.example .env
sudo chmod 600 .env
sudo nano .env                 # isi API_KEYS

sudo cp deploy/sekolah-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sekolah-api
curl http://127.0.0.1:8000/health
```

Setelah mengubah `.env`, jalankan `sudo systemctl restart sekolah-api`. Log dapat dilihat dengan `journalctl -u sekolah-api -f`.

## Reverse proxy dan HTTPS

Tanpa HTTPS, API key terkirim dalam bentuk terbaca. Arahkan domain ke server, lalu pakai salah satu konfigurasi berikut.

Caddy (HTTPS otomatis):

```
api.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

Nginx (sertifikat diurus terpisah, misalnya dengan Certbot):

```nginx
location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_read_timeout 90s;    # harus lebih lama dari UPSTREAM_TIMEOUT
}
```

Kemudian ubah `.env` dan jalankan ulang API:

```
TRUST_PROXY=true
```

Tanpa ini, semua pemanggil terlihat memakai IP proxy, sehingga whitelist IP dan rate limit mode publik tidak bekerja semestinya.

Jangan aktifkan `TRUST_PROXY` bila API bisa diakses langsung tanpa proxy, karena pemanggil dapat memalsukan IP-nya. Bila ada dua lapis proxy, misalnya Cloudflare di depan Nginx, IP yang terbaca adalah milik Cloudflare, kecuali Nginx diatur untuk memulihkan IP asli.

## Komputer sendiri

```bash
git clone https://github.com/gigihpakeh/sekolah-api.git
cd sekolah-api
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # isi API_KEYS atau AUTH_MODE=public
uvicorn app.main:app --reload --env-file .env --no-proxy-headers
```

Buka <http://127.0.0.1:8000/docs> untuk mencoba.

## Bila ada masalah

| Gejala | Penyebab dan solusi |
|---|---|
| `503 CONFIG_ERROR` | Baca pesannya di `/health`, perbaiki environment variable, lalu jalankan ulang atau deploy ulang |
| `401 INVALID_API_KEY` | Kirim hanya key-nya, tanpa `nama:` di depan |
| `403 IP_NOT_ALLOWED` | Periksa `ALLOWED_IPS`, dan `TRUST_PROXY` bila memakai reverse proxy |
| Browser menampilkan galat CORS | Tambahkan alamat situs Anda ke `CORS_ORIGINS`. Pastikan juga `/health` tidak menampilkan `CONFIG_ERROR` |
| `504 UPSTREAM_TIMEOUT` | Situs sumber lambat. Gunakan kata kunci lebih spesifik atau naikkan `UPSTREAM_TIMEOUT` |
| `502 UPSTREAM_ERROR` | Buka situs sumber di browser. Bila normal di sana, server Anda mungkin tidak bisa mengaksesnya |
| `502 UPSTREAM_CHANGED` | Tampilan situs sumber berubah. Perbarui ke versi terbaru atau laporkan lewat Issues |
