# Arsipal

**Buku agenda surat digital untuk kantor kecamatan.** Unggah surat PDF, biarkan
Arsipal membaca nomor, sifat, perihal, dan tanggalnya, lalu temukan kembali surat
mana pun, bahkan dari kata di dalam isinya.

[![CI](https://github.com/naufalizzuddin/arsipal/actions/workflows/ci.yml/badge.svg)](https://github.com/naufalizzuddin/arsipal/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django 5.2 LTS](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-WAL-003B57?logo=sqlite&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

![Dashboard Arsipal](docs/screenshots/02-dashboard.png)

## Latar belakang

Arsipal dibuat untuk pengarsipan surat di Kecamatan Banyumanik, Semarang. Sebelumnya
surat dinas dicatat manual dan dicari dengan membuka map satu per satu. Tantangannya:

- Petugas harus mengetik ulang nomor, sifat, dan perihal yang **sudah tertulis di surat**.
- Mencari surat lama butuh ingatan nomor yang tepat.
- Tidak ada catatan siapa mengubah atau menghapus dokumen.

Arsipal menjawab ketiganya: metadata dibaca otomatis dari PDF, pencarian menjangkau isi
surat, dan setiap tindakan tercatat di log audit.

## Fitur

| | |
| --- | --- |
| **Metadata otomatis** | Saat PDF dipilih, nomor, sifat, perihal, kode klasifikasi, dan tanggal surat langsung terisi di formulir. Petugas tinggal memeriksa. |
| **Cari sampai ke isi surat** | Satu kotak pencarian untuk nomor, perihal, klasifikasi, sifat, *dan* teks PDF, lengkap dengan cuplikan dan sorotan kata. |
| **Filter & urutan** | Sifat surat, rentang tanggal (inklusif), enam pilihan urutan, dan paginasi. |
| **Ekspor** | Excel (`.xlsx`) atau CSV sesuai filter aktif, aman dari *formula injection*. |
| **Pratinjau PDF** | Buka surat di jendela pratinjau tanpa meninggalkan daftar. |
| **Sampah & pemulihan** | Hapus bersifat *soft delete*; hanya admin yang bisa menghapus permanen. |
| **Jejak audit** | Log aktivitas (unggah, ubah, hapus, pulihkan) dan riwayat masuk lengkap dengan IP dan perangkat. |
| **Dashboard** | Ringkasan harian/bulanan, grafik surat per bulan, dan proporsi sifat surat. |
| **Mode terang & gelap** | Mengikuti sistem, bisa diganti manual, tanpa kedip saat memuat. |
| **Responsif** | Tabel berubah menjadi kartu di layar ponsel. |

<table>
  <tr>
    <td><img src="docs/screenshots/01-login.png" alt="Halaman masuk"></td>
    <td><img src="docs/screenshots/03-dokumen.png" alt="Pencarian isi dokumen dengan sorotan"></td>
  </tr>
  <tr>
    <td><img src="docs/screenshots/06-aktivitas.png" alt="Log aktivitas sebagai jejak audit"></td>
    <td><img src="docs/screenshots/04-dashboard-gelap.png" alt="Dashboard mode gelap"></td>
  </tr>
</table>

![Tampilan ponsel, terang dan gelap](docs/screenshots/05-ponsel.png)

## Keputusan teknis

**Desain "kertas & tinta".** Identitas visual diambil dari dunia kearsipan: latar kertas,
tinta biru, garis ganda kop surat di setiap judul halaman, tabel bernomor seperti buku
agenda, dan kartu statistik berbentuk map bertab. Aksen merahnya senada dengan fasad
kantor kecamatan. Semua warna berupa token CSS, sehingga mode gelap cukup mengganti token.

**Tanpa framework frontend.** Versi sebelumnya memuat Tailwind Play CDN (kompilasi CSS di
browser), SweetAlert2, dan Chart.js, total sekitar **670 KB JavaScript** di setiap halaman.
Kini seluruh antarmuka memakai satu file CSS (**~10 KB gzip**) dan satu file JS (**~5 KB gzip**).
Dialog memakai `<dialog>` bawaan browser, menu memakai `<details>`, dan grafik digambar
dengan elemen HTML biasa (bisa diakses keyboard, ada tabel untuk pembaca layar).
Huruf Roboto dimuat dari Google Fonts; jika jaringan kantor offline, tampilan otomatis
memakai huruf sistem tanpa merusak tata letak.

| | Sebelum | Sesudah |
| --- | --- | --- |
| JavaScript per halaman | ~670 KB (3 library) | ~14 KB (tanpa library) |
| Gambar latar login | 1,1 MB | 159 KB |
| Query dashboard | 8 × `len(queryset)` (memuat semua baris ke memori) | 6 query ringan, jumlahnya tetap berapa pun banyak dokumen |
| Aset statis | tanpa cache | nama ber-hash, gzip, cache 10 tahun (WhiteNoise) |

**Ekstraksi metadata** ([`arsip_database/pdf.py`](arsip_database/pdf.py)) membaca baris
`Nomor :`, `Sifat :`, `Perihal :`/`Hal :` dengan regex, mencocokkan sifat dengan daftar
baku (urutan diperhatikan agar "Amat Rahasia" tidak terbaca "Rahasia"), mengambil kode
klasifikasi dari awal nomor, dan mengenali tanggal berformat Indonesia ("12 Maret 2026").
Hasilnya selalu berupa saran: isian manual tidak pernah ditimpa.

**SQLite dengan WAL** (`journal_mode=WAL`, transaksi `IMMEDIATE`) agar pembacaan tidak
terblokir saat ada unggahan. Pilihan yang sesuai untuk satu kantor dengan beberapa petugas.

**Keamanan.** Semua halaman wajib login (`LoginRequiredMiddleware` bawaan Django 5.1+),
login dikunci sementara setelah 5 kali gagal, logout hanya lewat POST, file divalidasi dari
*magic bytes* `%PDF-` (bukan sekadar ekstensi) dan ukurannya dibatasi, unduhan lewat view
yang memeriksa sesi, sorotan pencarian di-*escape* (diuji terhadap XSS), dan container
berjalan sebagai user non-root.

## Menjalankan dengan Docker

Butuh Docker Desktop (Linux containers). Dari folder proyek:

```bash
docker compose up -d --build
```

```bash
docker compose exec web python manage.py createsuperuser
```

Buka **http://localhost:8001**. Migrasi berjalan otomatis saat container start.

### Coba dengan data contoh

Isi 72 surat contoh (PDF asli berisi teks, ditandai sebagai contoh) beserta akun demo:

```bash
docker compose exec web python manage.py seed_demo --password demo12345
```

Untuk demo publik, set `ARSIPAL_DEMO_MODE=true` dan `ARSIPAL_DEMO_PASSWORD` di `.env`.
Data contoh dibuat otomatis saat start dan akun demo tampil di halaman login.
`seed_demo --reset` hanya menghapus dokumen milik akun demo; data asli tidak tersentuh.

<details>
<summary>Konfigurasi environment</summary>

Salin `.env.example` menjadi `.env`, lalu sesuaikan.

| Variabel | Kegunaan | Bawaan |
| --- | --- | --- |
| `WEB_PORT` | Port di komputer host (terikat ke 127.0.0.1) | `8001` |
| `DJANGO_SECRET_KEY` | Secret Django; **wajib diganti** | contoh |
| `DJANGO_ALLOWED_HOSTS` | Host yang diizinkan | `localhost,127.0.0.1,web` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Origin HTTPS, mis. `https://arsip.contoh.go.id` | kosong |
| `DJANGO_SECURE_COOKIES` | `true` jika dilayani lewat HTTPS | `false` |
| `ARSIPAL_INSTANSI` | Nama instansi di antarmuka | `Kecamatan Banyumanik` |
| `ARSIPAL_MAX_UPLOAD_MB` | Batas ukuran PDF | `20` |
| `ARSIPAL_DEMO_MODE` / `_USERNAME` / `_PASSWORD` | Mode demo publik | nonaktif |

Database berada di volume `sqlite_data`, PDF di volume `document_data`. Keduanya bertahan
saat stop, rebuild, dan `docker compose down`. **`docker compose down -v` menghapus keduanya.**
Cadangkan database dan folder dokumen sebagai satu kesatuan.

</details>

<details>
<summary>Menjalankan tanpa Docker</summary>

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
python manage.py seed_demo --password demo12345
```

```bash
python manage.py runserver
```

Di macOS/Linux, aktifkan venv dengan `source .venv/bin/activate`.

</details>

<details>
<summary>Memperbarui dari versi sebelumnya</summary>

Migrasi `0002` menambahkan kolom baru (teks isi, pengunggah, sampah) tanpa mengubah data
lama. Setelah memperbarui, isi teks pencarian untuk dokumen lama:

```bash
docker compose exec web python manage.py ekstrak_teks
```

File lama tetap di lokasinya; unggahan baru disimpan per tahun/bulan (`arsip/2026/12/`).

</details>

## Struktur kode

| Lokasi | Isi |
| --- | --- |
| [`arsip/`](arsip/) | Settings dan URL utama |
| [`arsip_database/models.py`](arsip_database/models.py) | `Arsip` (dengan *soft delete*), `Aktivitas`, `LoginHistory` |
| [`arsip_database/pdf.py`](arsip_database/pdf.py) | Pembacaan teks & metadata PDF |
| [`arsip_database/demo.py`](arsip_database/demo.py) | Pembuat PDF surat contoh (tanpa dependensi tambahan) |
| [`arsip_database/management/commands/`](arsip_database/management/commands/) | `seed_demo`, `ekstrak_teks` |
| [`arsip_ui/views.py`](arsip_ui/views.py) | Dashboard, pencarian, ekspor, CRUD, sampah, audit |
| [`arsip_ui/static/arsip_ui/`](arsip_ui/static/arsip_ui/) | Design system CSS dan JS tanpa library |
| [`docker/`](docker/) | Entrypoint container |

## Pengujian

37 test mencakup ekstraksi metadata, pencarian (termasuk XSS dan parameter rusak),
rentang tanggal, ekspor, unggah/ubah/ganti file, sampah, hak akses admin, penguncian login,
dan jumlah query dashboard. CI menjalankan `ruff`, `check`, pemeriksaan migrasi, test, lalu
build dan *smoke test* image Docker.

```bash
python manage.py test
```

```bash
ruff check .
```

## Rencana berikutnya

- OCR untuk PDF hasil scan (mis. `ocrmypdf` + Tesseract) agar ikut terbaca dan tercari.
- Pencarian teks penuh berperingkat dengan SQLite FTS5.
- Disposisi surat dan pengingat tindak lanjut.

---

<details>
<summary><b>English summary</b></summary>

Arsipal is a digital letter registry built for a sub-district office in Semarang,
Indonesia. Staff upload PDF letters; the app extracts the letter number, classification,
confidentiality level, subject, and date from the PDF text, and makes every document
searchable down to its content, with highlighted snippets.

Highlights: Django 5.2 LTS, SQLite in WAL mode, a hand-written "paper & ink" design system
with light/dark themes and no frontend libraries (~670 KB of JS replaced by ~14 KB),
server-side Excel/CSV export, soft delete with admin-only purge, a full audit log, login
throttling, 37 tests, and a CI pipeline with a Docker smoke test.

</details>
