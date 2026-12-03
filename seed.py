import hashlib
import secrets
from datetime import datetime, timedelta

from database import SessionLocal, engine
from models import Base, Post, User
from utils import estimate_reading_time, generate_slug


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    pwd_hash = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${pwd_hash}"


def run_seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    try:
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            existing_user = db.query(User).filter(User.username == "penulis1").first()
        if not existing_user:
            existing_user = User(
                username="penulis1",
                password_hash=hash_password("demo1234"),
            )
            db.add(existing_user)
            db.flush()  # Mengambil ID user baru sebelum db.commit()
        sample_articles = [
            {
                "title": "Rekap Workshop Dasar Mikrokontroler & Pemrograman ESP32",
                "category": "Liputan",
                "author_name": "Divisi Riset & Pengembangan",
                "summary": "Ringkasan pelatihan praktik kendali aktuator, pembacaan sensor suhu, dan koneksi Wi-Fi menggunakan board ESP32.",
                "days_ago": 4,
                "content_md": """## Ringkasan Kegiatan

Divisi Riset & Pengembangan menyelenggarakan **Workshop Dasar Mikrokontroler & ESP32** yang diikuti oleh 45 mahasiswa. Peserta mempelajari arsitektur pin GPIO, komunikasi serial, serta pengiriman data sensor ke jaringan lokal.

### Materi yang Dipelajari
* Konfigurasi lingkungan pengembangan dan *flashing* firmware ke ESP32.
* Pembacaan data sensor digital menggunakan protokol **I2C**.
* Pembuatan *endpoint* HTTP sederhana untuk memantau status perangkat.""",
            },
            {
                "title": "Memulai Pemrograman Kompetitif: Kompleksitas Waktu & Struktur Data Dasar",
                "category": "Artikel Teknis",
                "author_name": "Tim Pelatihan Kompetisi",
                "summary": "Panduan awal menganalisis efisiensi algoritma menggunakan notasi Big-O sebelum memilih struktur data.",
                "days_ago": 3,
                "content_md": """## Mengapa Efisiensi Algoritma Penting?

Dalam kompetisi pemrograman, solusi benar belum tentu lolos batas waktu (*Time Limit Exceeded*). Biasakan menghitung jumlah operasi berdasarkan batasan masukan sebelum menulis kode.

### Contoh Pencarian Biner di C++

```cpp
#include <iostream>
#include <vector>
#include <algorithm>

using namespace std;

int main() {
    vector<int> data = {14, 3, 27, 9, 18};
    sort(data.begin(), data.end());

    if (binary_search(data.begin(), data.end(), 9)) {
        cout << "Elemen ditemukan" << endl;
    }
    return 0;
}
```""",
            },
            {
                "title": "Alur Pendaftaran Delegasi Kompetisi Inovasi Teknologi Mahasiswa 2026",
                "category": "Pengumuman",
                "author_name": "Sekretariat Organisasi",
                "summary": "Informasi jadwal seleksi internal, persyaratan berkas proposal, dan ketentuan pembentukan tim delegasi.",
                "days_ago": 1,
                "content_md": """## Informasi Seleksi Internal

Organisasi membuka pendaftaran seleksi tim delegasi untuk **Kompetisi Inovasi Teknologi Mahasiswa 2026**. Setiap tim terdiri dari 3 mahasiswa aktif.

### Lini Masa Pendaftaran

| Tahapan | Tanggal Pelaksanaan | Keterangan |
| :--- | :--- | :--- |
| Unggah Abstrak | 5 – 15 Desember 2026 | Melalui formulir daring |
| Peninjauan Proposal | 16 – 19 Desember 2026 | Evaluasi tim mentor |
| Pengumuman Delegasi | 21 Desember 2026 | Dipublikasikan di portal ini |""",
            },
            {
                "title": "Mengenal Arsitektur Smart Grid dan Tantangan Efisiensi Energi Terbarukan",
                "category": "Riset",
                "author_name": "Kelompok Studi Sistem Tenaga",
                "summary": "Tinjauan teknis mengenai integrasi sensor dua arah dan manajemen beban cerdas pada jaringan distribusi listrik.",
                "days_ago": 0,
                "content_md": """## Transisi Menuju Jaringan Listrik Cerdas

Jaringan kelistrikan konvensional dirancang untuk aliran daya satu arah. Kehadiran pembangkit energi terbarukan skala kecil menuntut sistem distribusi yang responsif terhadap fluktuasi beban.

### Komponen Utama Smart Grid
* **Advanced Metering Infrastructure (AMI):** Pencatatan profil konsumsi daya secara berkala.
* **Otomasi Distribusi:** Mempercepat isolasi gangguan agar pemadaman minimal.
* **Penyimpanan Energi:** Menyeimbangkan pasokan saat produksi panel surya menurun.""",
            },
        ]

        now = datetime.utcnow()
        inserted = 0

        for item in sample_articles:
            slug = generate_slug(item["title"])
            if not db.query(Post).filter(Post.slug == slug).first():
                post = Post(
                    user_id=existing_user.id,
                    title=item["title"],
                    slug=slug,
                    category=item["category"],
                    summary=item["summary"],
                    content_md=item["content_md"],
                    reading_time=estimate_reading_time(item["content_md"]),
                    is_published=True,
                    created_at=now - timedelta(days=item["days_ago"]),
                )
                db.add(post)
                inserted += 1

        db.commit()
        print(f"Berhasil menambahkan {inserted} artikel contoh.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()