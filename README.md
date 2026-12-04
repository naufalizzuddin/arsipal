# Arsipal

[![CI](https://github.com/naufalizzuddin/arsipal/actions/workflows/ci.yml/badge.svg)](https://github.com/naufalizzuddin/arsipal/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django 5.2](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django&logoColor=white)

Aplikasi web untuk mengarsipkan surat dinas dalam bentuk PDF. Dibuat untuk
Kantor Kecamatan Banyumanik, Semarang.

Surat dinas hampir selalu punya kepala surat yang sama: ada baris *Nomor*, *Sifat*,
*Lampiran*, *Perihal*, dan tanggal surat. Arsipal memanfaatkan pola itu. Saat PDF
diunggah, isian tersebut dibaca dari teks PDF dan langsung mengisi formulir, jadi
petugas cukup memeriksa, tidak perlu mengetik ulang. Teks surat juga disimpan, sehingga
surat bisa dicari dari kata apa pun yang ada di dalamnya, bukan hanya dari nomornya.

![Dashboard](docs/screenshots/02-dashboard.png)

## Daftar isi

- [Tampilan](#tampilan)
- [Cara kerja](#cara-kerja)
- [Spesifikasi](#spesifikasi)
- [Menjalankan aplikasi](#menjalankan-aplikasi)
- [Perintah yang sering dipakai](#perintah-yang-sering-dipakai)
- [Struktur folder](#struktur-folder)
- [Pengujian](#pengujian)
- [Catatan teknis](#catatan-teknis)

## Tampilan

Screenshot di bawah memakai data contoh dari perintah `seed_demo` (lihat
[Mencoba dengan data contoh](#mencoba-dengan-data-contoh)).

**Halaman masuk.** Foto latar adalah kantor Kecamatan Banyumanik. Jika mode demo aktif,
akun demo ditampilkan di bawah formulir.

![Halaman masuk](docs/screenshots/01-login.png)

**Dashboard.** Menampilkan jumlah arsip, unggahan hari ini dan bulan ini, isi sampah,
grafik jumlah surat per bulan (bulan tertinggi diberi warna merah), dan proporsi sifat
surat. Klik salah satu sifat untuk langsung memfilter daftar dokumen.

**Daftar dokumen.** Satu kotak pencarian untuk nomor, perihal, klasifikasi, dan isi surat.
Kalau kata yang dicari hanya ada di isi PDF, potongan kalimatnya ikut ditampilkan dengan
kata tersebut ditandai. Contoh di bawah mencari kata "koordinasi".

![Pencarian dokumen](docs/screenshots/03-dokumen.png)

**Log aktivitas.** Setiap unggah, ubah, pindah ke sampah, pulihkan, dan hapus permanen
dicatat beserta pelakunya. Catatan tetap ada walaupun dokumennya sudah dihapus.

![Log aktivitas](docs/screenshots/06-aktivitas.png)

**Mode gelap dan tampilan ponsel.** Tema mengikuti pengaturan perangkat dan bisa diganti
lewat tombol *Tema*. Di layar kecil, tabel berubah menjadi kartu agar tetap terbaca.

![Mode gelap](docs/screenshots/04-dashboard-gelap.png)

![Tampilan ponsel](docs/screenshots/05-ponsel.png)

## Cara kerja

1. Petugas membuka **Unggah dokumen** lalu memilih atau menyeret file PDF.
2. PDF langsung tampil di sebelah kiri. Di belakang layar, server membaca teks dua
   halaman pertama dan mengirim balik hasilnya.
3. Kolom yang masih kosong terisi otomatis dan diberi warna agar mudah diperiksa.
   Kolom yang sudah diketik petugas tidak akan ditimpa.
4. Setelah disimpan, seluruh teks PDF ikut disimpan untuk keperluan pencarian, dan
   aktivitas "mengunggah" tercatat di log.

Contoh kepala surat dan hasil yang dibaca:

```text
                     PEMERINTAH KOTA SEMARANG
                     KECAMATAN BANYUMANIK
                                            Semarang, 12 Maret 2026
Nomor    : 005/123/03/2026
Sifat    : Segera
Lampiran : -
Perihal  : Undangan Rapat Koordinasi Musrenbang
```

| Kolom | Hasil | Asal |
| --- | --- | --- |
| Nomor surat | `005/123/03/2026` | baris `Nomor :` |
| Sifat | `Segera` | baris `Sifat :`, dicocokkan ke daftar sifat baku |
| Perihal | `Undangan Rapat Koordinasi Musrenbang` | baris `Perihal :` atau `Hal :` |
| Klasifikasi | `005` | bagian awal nomor surat |
| Tanggal surat | `12 Maret 2026` | tanggal pertama berformat Indonesia |

Hasil pembacaan adalah saran. Jika PDF berupa hasil scan (gambar tanpa teks), formulir
tetap bisa diisi manual dan aplikasi akan memberi tahu bahwa teks tidak ditemukan.

## Spesifikasi

### Teknologi

| Bagian | Yang dipakai |
| --- | --- |
| Bahasa & framework | Python 3.12, Django 5.2 LTS |
| Database | SQLite (mode WAL) |
| Baca PDF | pypdf |
| Ekspor Excel | openpyxl |
| Server produksi | Gunicorn + WhiteNoise untuk file statis |
| Tampilan | HTML template Django, satu file CSS dan satu file JavaScript buatan sendiri, tanpa framework frontend |
| Huruf | Roboto dan Roboto Mono, disajikan sendiri (lisensi SIL OFL) |
| Deploy | Docker Compose |

### Data yang disimpan untuk setiap surat

| Kolom | Wajib | Keterangan |
| --- | --- | --- |
| File PDF | ya | maksimal 20 MB (bisa diubah), harus benar-benar PDF |
| Tanggal surat | ya | diisi otomatis jika ditemukan di PDF |
| Nomor surat | tidak | maks. 200 karakter |
| Sifat | tidak | pilihan: Biasa, Penting, Segera, Sangat Segera, Rahasia, Amat Rahasia, Khusus, Tidak ada |
| Klasifikasi | tidak | kode klasifikasi arsip, mis. `005` |
| Perihal | tidak | maks. 200 karakter |
| Isi teks | otomatis | teks PDF untuk pencarian, tidak tampil di formulir |
| Pengunggah, waktu unggah, waktu diubah | otomatis | |

### Hak akses

Semua halaman wajib login. Akun dibuat oleh admin lewat menu **Panel admin** (`/admin/`).

| Kemampuan | Petugas | Admin |
| --- | :---: | :---: |
| Melihat, mencari, mengekspor dokumen | ✓ | ✓ |
| Mengunggah dan mengubah dokumen | ✓ | ✓ |
| Memindahkan ke sampah dan memulihkan | ✓ | ✓ |
| Melihat log aktivitas | ✓ | ✓ |
| Melihat riwayat masuk | milik sendiri | semua akun |
| Menghapus permanen dari sampah | | ✓ |
| Mengelola akun lewat Panel admin | | ✓ |

"Admin" adalah akun dengan status *staff*. Akun yang dibuat dengan `createsuperuser`
otomatis termasuk admin.

### Halaman

| Alamat | Isi |
| --- | --- |
| `/dashboard/` | ringkasan dan grafik |
| `/dokumen/` | daftar, pencarian, filter, ekspor |
| `/dokumen/tambah/` | unggah dokumen baru |
| `/dokumen/<id>/ubah/` | ubah metadata atau ganti file |
| `/sampah/` | dokumen yang dihapus |
| `/aktivitas/` | log aktivitas |
| `/riwayat-masuk/` | riwayat login |
| `/healthz/` | cek kesehatan server (tanpa login, dipakai Docker) |

### Batasan yang perlu diketahui

- PDF hasil scan belum bisa dibaca karena belum ada OCR. Dokumen tetap tersimpan, hanya
  saja isinya tidak ikut tercari.
- Pembacaan metadata mengandalkan label `Nomor :`, `Sifat :`, `Perihal :`/`Hal :`.
  Surat dengan format kepala yang sangat berbeda perlu diisi manual.
- SQLite cocok untuk satu kantor dengan beberapa petugas. Untuk banyak kantor sekaligus,
  sebaiknya pindah ke PostgreSQL.
- Butuh browser versi 2023 ke atas (Chrome, Edge, Firefox, atau Safari terbaru).

## Menjalankan aplikasi

### Dengan Docker (disarankan)

Butuh Docker Desktop. Dari folder proyek:

```bash
docker compose up -d --build
```

Buat akun admin pertama:

```bash
docker compose exec web python manage.py createsuperuser
```

Buka http://localhost:8001 lalu masuk dengan akun tersebut. Migrasi database berjalan
otomatis setiap container dinyalakan.

Database disimpan di volume `sqlite_data` dan file PDF di volume `document_data`.
Keduanya tetap aman saat container dimatikan, di-*rebuild*, atau `docker compose down`.
Hati-hati dengan `docker compose down -v` karena perintah itu menghapus kedua volume.

### Mencoba dengan data contoh

Perintah ini membuat akun `demo` dan 72 surat contoh. PDF-nya berisi teks sungguhan
sehingga fitur baca otomatis dan pencarian bisa dicoba. Semua surat contoh memakai
instansi fiktif dan diberi tanda "bukan surat resmi".

```bash
docker compose exec web python manage.py seed_demo --password demo12345
```

Untuk membuat ulang data contoh, tambahkan `--reset`. Yang dihapus hanya dokumen milik
akun demo, dokumen lain tidak tersentuh.

Kalau aplikasi ingin dipasang sebagai demo publik, isi `ARSIPAL_DEMO_MODE=true` dan
`ARSIPAL_DEMO_PASSWORD` di file `.env`. Data contoh akan dibuat saat container start
dan akun demo ditampilkan di halaman masuk.

### Tanpa Docker

```bash
python -m venv .venv
```

```bash
.venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

```bash
python manage.py migrate
```

```bash
python manage.py createsuperuser
```

```bash
python manage.py runserver
```

Di macOS/Linux, aktifkan venv dengan `source .venv/bin/activate`. Aplikasi terbuka di
http://127.0.0.1:8000.

### Pengaturan (.env)

Salin `.env.example` menjadi `.env`, lalu ubah yang perlu.

| Variabel | Fungsi | Bawaan |
| --- | --- | --- |
| `WEB_PORT` | port di komputer | `8001` |
| `DJANGO_SECRET_KEY` | kunci rahasia Django; jika kosong, dibuat acak sekali dan disimpan di volume data. Nilai contoh ditolak saat `DJANGO_DEBUG=false` | kosong (otomatis) |
| `DJANGO_ALLOWED_HOSTS` | nama host yang boleh mengakses | `localhost,127.0.0.1,web` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | isi jika diakses lewat domain HTTPS | kosong |
| `DJANGO_SECURE_COOKIES` | `true` jika memakai HTTPS | `false` |
| `ARSIPAL_INSTANSI` | nama instansi yang tampil di aplikasi | `Kecamatan Banyumanik` |
| `ARSIPAL_MAX_UPLOAD_MB` | batas ukuran PDF | `20` |
| `ARSIPAL_DEMO_MODE` | tampilkan akun demo di halaman masuk | `false` |
| `ARSIPAL_DEMO_USERNAME`, `ARSIPAL_DEMO_PASSWORD` | akun demo | `demo`, kosong |

### Memperbarui dari versi lama

Data lama tidak hilang; migrasi hanya menambah kolom baru. Setelah memperbarui, jalankan
perintah berikut sekali supaya dokumen lama ikut bisa dicari dari isinya:

```bash
docker compose exec web python manage.py ekstrak_teks
```

## Perintah yang sering dipakai

| Keperluan | Perintah |
| --- | --- |
| Menyalakan | `docker compose up -d` |
| Mematikan | `docker compose stop` |
| Menerapkan perubahan kode | `docker compose up -d --build` |
| Melihat log | `docker compose logs --tail=100 web` |
| Membuat akun admin | `docker compose exec web python manage.py createsuperuser` |
| Mengisi data contoh | `docker compose exec web python manage.py seed_demo --password <sandi>` |
| Membaca ulang teks PDF lama | `docker compose exec web python manage.py ekstrak_teks` |
| Menjalankan test | `docker compose exec web python manage.py test` |

## Struktur folder

```text
arsip/                     pengaturan dan URL utama Django
arsip_database/
  models.py                tabel Arsip, Aktivitas, LoginHistory
  pdf.py                   pembacaan teks dan metadata PDF
  demo.py                  pembuat PDF surat contoh
  management/commands/     perintah seed_demo dan ekstrak_teks
  tests.py                 test untuk pembacaan PDF dan model
arsip_ui/
  views.py                 semua halaman
  forms.py                 formulir dokumen, filter, login
  templates/arsip_ui/      template HTML
  static/arsip_ui/         app.css, app.js, logo, foto latar
  tests.py                 test untuk halaman dan alur pengguna
docker/entrypoint.py       migrasi otomatis saat container start
docs/screenshots/          gambar untuk README
```

## Pengujian

Ada 43 test otomatis. Yang diuji antara lain: pembacaan metadata dari PDF, pencarian
(termasuk input yang rusak dan percobaan XSS), rentang tanggal, ekspor Excel/CSV, unggah
dan ganti file, alur sampah, hak akses admin, penguncian login, dan jumlah query dashboard.

```bash
python manage.py test
```

Setiap push ke GitHub menjalankan pemeriksaan kode (ruff), test, dan uji build Docker
lewat GitHub Actions.

## Catatan teknis

Beberapa keputusan yang diambil dan alasannya:

- **Tanpa framework frontend.** Versi sebelumnya memuat Tailwind (yang menyusun CSS di
  browser), SweetAlert2, dan Chart.js, sekitar 670 KB JavaScript per halaman. Sekarang
  diganti satu file CSS (sekitar 10 KB setelah dikompres) dan satu file JS (sekitar 5 KB).
  Dialog konfirmasi memakai elemen `<dialog>` bawaan browser, dan grafik dibuat dari
  elemen HTML biasa.
- **Foto latar login** dikecilkan dari 1,1 MB menjadi 159 KB.
- **Dashboard** sebelumnya menghitung jumlah dengan memuat semua baris ke memori. Sekarang
  memakai query agregat, dan jumlah query-nya tetap 6 berapa pun banyak dokumennya.
  Hitungan "hari ini"/"bulan ini" dan grafik bulanan tidak memakai lookup `__date`, `__month`, atau `ExtractYear`
  yang di SQLite menjalankan fungsi Python di setiap baris. Ditambah index gabungan
  `(dihapus_pada, tanggal_input)`, dashboard dengan 20.000 dokumen turun dari sekitar
  850 ms menjadi sekitar 160 ms (diukur di laptop pengembang).
- **Keamanan.** Login dikunci 15 menit setelah 5 kali gagal, logout hanya lewat POST, file
  dicek isinya (bukan hanya ekstensinya), file PDF hanya bisa dibuka oleh pengguna yang
  login, dan hasil ekspor dilindungi dari formula berbahaya di Excel.
- **Hapus aman.** Menghapus dokumen memindahkannya ke Sampah lebih dulu. Hapus permanen
  hanya bisa dilakukan admin dan ikut menghapus file PDF-nya.
- **Huruf** Roboto dan Roboto Mono disajikan dari server sendiri (woff2 variabel, subset
  latin, sekitar 76 KB). Tidak ada permintaan ke Google Fonts, sehingga tampilan tetap
  utuh di intranet tanpa internet dan alamat IP pegawai tidak terkirim ke pihak ketiga.
- **Kunci rahasia.** Jika `DJANGO_SECRET_KEY` kosong, kunci acak dibuat sekali dan
  disimpan di volume data. Nilai contoh dari repositori ditolak saat `DJANGO_DEBUG=false`.

Yang belum dikerjakan dan bisa jadi pengembangan berikutnya: OCR untuk PDF hasil scan,
pencarian teks penuh berperingkat (SQLite FTS5), dan fitur disposisi surat.
