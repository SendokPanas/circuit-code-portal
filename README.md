# Circuit & Code — Multi-User Blog & Student Chapter Portal

Platform publikasi artikel teknis dan liputan kegiatan berbasis **Server-Side Rendering (SSR)** yang dibangun menggunakan FastAPI, SQLAlchemy ORM, Jinja2, dan Tailwind CSS.

## Fitur Utama & Arsitektur

* **Multi-User Authentication & Session Security:** Registrasi terbuka (`/register`) dan login berbasis *cryptographically signed cookie* (`Starlette SessionMiddleware` + `itsdangerous`) dengan *hashing* kata sandi **PBKDF2-HMAC-SHA256** (100.000 iterasi + *per-user random salt*).
* **Object-Level Ownership Isolation:** Relasi *one-to-many* (`User` $\rightarrow$ `Post`) melalui `ForeignKey`. Setiap penulis hanya dapat melihat, mengubah, atau menghapus artikel miliknya sendiri di `/dashboard`; akses lintas pengguna ditolak pada level server dengan respons **HTTP 403 Forbidden**.
* **Markdown Publishing & Media Handling:** Mendukung penulisan konten dalam format Markdown (*fenced code blocks*, tabel, dan pemformatan teks), estimasi waktu baca otomatis, pengaturan tanggal publikasi kustom, serta unggahan gambar sampul maupun gambar sisipan artikel.
* **Pencarian & Filter Dinamis:** Kueri SQL *case-insensitive* (`ILIKE`) pada judul dan ringkasan artikel yang dikombinasikan dengan filter kategori.

## Struktur Proyek

```text
├── database.py      # Konfigurasi SQLAlchemy engine & session dependency injection
├── models.py        # Definisi skema tabel ORM (User & Post) beserta relasi ForeignKey
├── utils.py         # Generator URL slug, kalkulator waktu baca, & parser Markdown
├── seed.py          # Pengisi akun dan artikel awal otomatis (idempotent)
├── main.py          # Definisi rute publik, autentikasi sesi, otorisasi CRUD, & upload file
└── templates/       # Cetakan antarmuka Jinja2 + Tailwind CSS
```

## Menjalankan Secara Lokal dengan `uv`

```bash
git clone [https://github.com/SendokPanas/circuit-code-portal.git](https://github.com/SendokPanas/circuit-code-portal.git)
cd circuit-code-portal
uv sync
uv run fastapi dev main.py
```

Buka `http://127.0.0.1:8000` di peramban.

* **Akun Demo Bawaan:** `penulis1` / `demo1234` (atau buat akun baru melalui `/register`).