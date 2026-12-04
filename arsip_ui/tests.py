import csv
import io
import tempfile
from datetime import date, timedelta
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from arsip.kunci import KUNCI_DEVELOPMENT, muat_secret_key
from arsip_database.demo import buat_pdf_surat
from arsip_database.models import Aktivitas, Arsip, LoginHistory
from arsip_ui.templatetags.arsipal import sorot


def pdf_surat(**kwargs):
    data = {"nomor": "005/1/01/2026", "perihal": "Undangan Rapat Koordinasi", "sifat": "Penting",
            "tanggal": date(2026, 1, 15)}
    data.update(kwargs)
    return buat_pdf_surat(**data)


@override_settings(ALLOWED_HOSTS=["testserver"])
class BaseTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)
        User = get_user_model()
        self.user = User.objects.create_user("petugas", password="sandi-uji-123", first_name="Sari")
        self.admin = User.objects.create_user("kepala", password="sandi-uji-123", is_staff=True)

    def arsip(self, **kwargs):
        defaults = {"tanggal_surat": date(2026, 1, 15), "nomor": "005/1/01/2026",
                    "perihal": "Undangan Rapat", "sifat": "Biasa"}
        defaults.update(kwargs)
        isi = defaults.pop("isi_teks", "")
        a = Arsip(**defaults, isi_teks=isi)
        a.file.save("surat.pdf", ContentFile(pdf_surat()), save=False)
        a.save()
        return a


class AutentikasiTests(BaseTestCase):
    def test_halaman_wajib_login(self):
        for url in ["/dashboard/", "/dokumen/", "/sampah/", "/aktivitas/", "/dokumen/ekspor/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response["Location"].startswith("/login/"), url)

    def test_healthz_publik(self):
        self.assertEqual(self.client.get("/healthz/").json(), {"status": "ok"})

    def test_login_mencatat_riwayat_dan_ip(self):
        response = self.client.post("/login/", {"username": "petugas", "password": "sandi-uji-123"},
                                    REMOTE_ADDR="10.0.0.7", HTTP_USER_AGENT="Mozilla/5.0 (Windows NT 10.0) Chrome/130")
        self.assertRedirects(response, "/dashboard/")
        riwayat = LoginHistory.objects.get(user=self.user)
        self.assertEqual(riwayat.ip_address, "10.0.0.7")
        self.assertIn("Chrome", riwayat.user_agent)

    @override_settings(ARSIPAL_LOGIN_MAX_GAGAL=3)
    def test_login_dikunci_setelah_gagal_berulang(self):
        for _ in range(3):
            self.client.post("/login/", {"username": "petugas", "password": "salah"})
        response = self.client.post("/login/", {"username": "petugas", "password": "sandi-uji-123"})
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Terlalu banyak percobaan", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_hanya_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.assertRedirects(self.client.post("/logout/"), "/login/", fetch_redirect_response=False)


class DashboardTests(BaseTestCase):
    def test_ringkasan_dan_sifat(self):
        self.arsip(sifat="Rahasia")
        self.arsip(sifat="Amat Rahasia")
        self.arsip(sifat="Biasa").pindahkan_ke_sampah()
        self.client.force_login(self.user)
        response = self.client.get("/dashboard/")
        self.assertEqual(response.context["ringkasan"]["total"], 2)
        self.assertEqual(response.context["ringkasan"]["sampah"], 1)
        per_sifat = {s["nilai"]: s["jumlah"] for s in response.context["sifat_list"]}
        # "Amat Rahasia" tidak ikut terhitung sebagai "Rahasia".
        self.assertEqual(per_sifat, {"Rahasia": 1, "Amat Rahasia": 1})
        self.assertEqual(response.context["grafik"]["data"]["2026"][0], 2)

    def test_hitungan_hari_dan_bulan_ini_sesuai_batas_waktu_lokal(self):
        sekarang = timezone.localtime()
        awal_hari = sekarang.replace(hour=0, minute=0, second=0, microsecond=0)
        awal_bulan = awal_hari.replace(day=1)
        waktu = {
            "hari_ini": awal_hari,
            "kemarin_malam": awal_hari - timedelta(seconds=1),
            "bulan_lalu": awal_bulan - timedelta(seconds=1),
        }
        for nama, saat in waktu.items():
            a = self.arsip(perihal=nama)
            Arsip.objects.filter(pk=a.pk).update(tanggal_input=saat)
        terhapus = self.arsip(perihal="di sampah")
        terhapus.pindahkan_ke_sampah()
        Arsip.objects.filter(pk=terhapus.pk).update(tanggal_input=awal_hari)

        self.client.force_login(self.user)
        ringkasan = self.client.get("/dashboard/").context["ringkasan"]
        self.assertEqual(ringkasan["hari_ini"], 1)
        # "Kemarin malam" masih bulan ini, kecuali hari ini tanggal 1.
        self.assertEqual(ringkasan["bulan_ini"], 1 if sekarang.day == 1 else 2)

    def test_jumlah_query_tetap(self):
        for _ in range(5):
            self.arsip()
        self.client.force_login(self.user)
        self.client.get("/dashboard/")
        with self.assertNumQueries(8):
            self.client.get("/dashboard/")


class PencarianTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)
        self.a = self.arsip(nomor="005/10/2026", perihal="Undangan Musrenbang", klasifikasi="005",
                            sifat="Penting", tanggal_surat=date(2026, 1, 1))
        self.b = self.arsip(nomor="470/20/2026", perihal="Permohonan Data", klasifikasi="470",
                            sifat="Biasa", tanggal_surat=date(2026, 1, 31),
                            isi_teks="Mohon dikirimkan rekap kependudukan semester pertama.")

    def hasil(self, **params):
        response = self.client.get("/dokumen/", params)
        self.assertEqual(response.status_code, 200)
        return {d.pk for d in response.context["dokumen"]}

    def test_cari_di_metadata_dan_isi(self):
        self.assertEqual(self.hasil(q="musrenbang"), {self.a.pk})
        self.assertEqual(self.hasil(q="kependudukan"), {self.b.pk})
        self.assertEqual(self.hasil(q="470"), {self.b.pk})  # klasifikasi & nomor

    def test_cuplikan_isi_dan_sorotan(self):
        response = self.client.get("/dokumen/", {"q": "kependudukan"})
        self.assertContains(response, "<mark>kependudukan</mark>")

    def test_sorotan_aman_dari_xss(self):
        self.arsip(perihal="<script>alert(1)</script> rapat")
        response = self.client.get("/dokumen/", {"q": "rapat"})
        self.assertNotContains(response, "<script>alert(1)</script>")
        self.assertContains(response, "&lt;script&gt;")

    def test_sorotan_tidak_merusak_entitas_html(self):
        # Sebelumnya teks di-escape dulu, sehingga "27" cocok di dalam "&#x27;".
        self.assertEqual(sorot("Rapat Jum'at", ["27"]), "Rapat Jum&#x27;at")
        self.assertEqual(sorot("PT A & B", ["amp"]), "PT A &amp; B")
        self.assertEqual(sorot("Nomor 27 & 28", ["27"]), "Nomor <mark>27</mark> &amp; 28")
        self.assertEqual(sorot("<b>Rapat</b>", ["rapat"]), "&lt;b&gt;<mark>Rapat</mark>&lt;/b&gt;")

    def test_rentang_tanggal_inklusif(self):
        self.assertEqual(self.hasil(dari="2026-01-01", sampai="2026-01-31"), {self.a.pk, self.b.pk})
        self.assertEqual(self.hasil(dari="2026-01-31"), {self.b.pk})
        # Rentang terbalik ditukar otomatis.
        self.assertEqual(self.hasil(dari="2026-01-31", sampai="2026-01-01"), {self.a.pk, self.b.pk})

    def test_filter_sifat_dan_parameter_tidak_valid(self):
        self.assertEqual(self.hasil(sifat="Penting"), {self.a.pk})
        # Parameter rusak tidak lagi menyebabkan error 500.
        self.assertEqual(self.hasil(dari="bukan-tanggal"), {self.a.pk, self.b.pk})
        self.assertEqual(self.hasil(urut="; DROP TABLE"), {self.a.pk, self.b.pk})

    def test_dokumen_di_sampah_tidak_tampil(self):
        self.b.pindahkan_ke_sampah()
        self.assertEqual(self.hasil(), {self.a.pk})

    def test_paginasi(self):
        for i in range(20):
            self.arsip(nomor=f"X/{i}")
        response = self.client.get("/dokumen/", {"page": 2})
        self.assertEqual(len(response.context["dokumen"]), 22 - 15)


class EksporTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)
        self.arsip(perihal="=HYPERLINK(\"http://contoh\")", nomor="A/1")
        self.arsip(perihal="Rapat & koordinasi <penting>", nomor="B/2", sifat="Penting")

    def test_csv_dengan_bom_dan_aman_formula(self):
        response = self.client.get("/dokumen/ekspor/", {"format": "csv"})
        isi = response.content.decode("utf-8")
        self.assertTrue(isi.startswith("﻿"))
        baris = list(csv.reader(io.StringIO(isi.lstrip("﻿"))))
        self.assertEqual(baris[0][2], "Nomor")
        perihal = {b[4] for b in baris[1:]}
        self.assertIn("'=HYPERLINK(\"http://contoh\")", perihal)
        self.assertIn("Rapat & koordinasi <penting>", perihal)

    def test_xlsx_mengikuti_filter(self):
        response = self.client.get("/dokumen/ekspor/", {"format": "xlsx", "sifat": "Penting"})
        self.assertEqual(response["Content-Type"],
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        ws = load_workbook(io.BytesIO(response.content)).active
        self.assertEqual(ws.max_row, 2)
        self.assertEqual(ws["E2"].value, "Rapat & koordinasi <penting>")


class DokumenCrudTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.user)

    def test_unggah_mengisi_metadata_dari_pdf(self):
        berkas = SimpleUploadedFile("surat.pdf", pdf_surat(sifat="Sangat Segera"), "application/pdf")
        response = self.client.post("/dokumen/tambah/", {"file": berkas, "sifat": ""})
        self.assertRedirects(response, "/dokumen/")
        a = Arsip.objects.get()
        self.assertEqual(a.nomor, "005/1/01/2026")
        self.assertEqual(a.perihal, "Undangan Rapat Koordinasi")
        self.assertEqual(a.sifat, "Sangat Segera")
        self.assertEqual(a.klasifikasi, "005")
        self.assertEqual(a.tanggal_surat, date(2026, 1, 15))
        self.assertIn("Undangan Rapat Koordinasi", a.isi_teks)
        self.assertEqual(a.diunggah_oleh, self.user)
        self.assertTrue(Aktivitas.objects.filter(aksi="unggah", arsip=a).exists())

    def test_isian_manual_tidak_ditimpa(self):
        berkas = SimpleUploadedFile("surat.pdf", pdf_surat(), "application/pdf")
        self.client.post("/dokumen/tambah/", {"file": berkas, "perihal": "Judul saya", "tanggal_surat": "2025-05-05"})
        a = Arsip.objects.get()
        self.assertEqual(a.perihal, "Judul saya")
        self.assertEqual(a.tanggal_surat, date(2025, 5, 5))

    def test_tolak_file_bukan_pdf(self):
        palsu = SimpleUploadedFile("virus.pdf", b"MZ bukan pdf", "application/pdf")
        response = self.client.post("/dokumen/tambah/", {"file": palsu, "tanggal_surat": "2026-01-01"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "bukan PDF yang valid")
        self.assertFalse(Arsip.objects.exists())

    @override_settings(ARSIPAL_MAX_UPLOAD_MB=0)
    def test_tolak_file_terlalu_besar(self):
        berkas = SimpleUploadedFile("besar.pdf", pdf_surat(), "application/pdf")
        response = self.client.post("/dokumen/tambah/", {"file": berkas, "tanggal_surat": "2026-01-01"})
        self.assertContains(response, "melebihi batas")

    def test_tanggal_wajib_jika_tidak_ditemukan(self):
        tanpa_teks = SimpleUploadedFile("scan.pdf", b"%PDF-1.4\n%%EOF", "application/pdf")
        response = self.client.post("/dokumen/tambah/", {"file": tanpa_teks})
        self.assertContains(response, "Tanggal surat wajib diisi")

    def test_ubah_tanpa_mengganti_file(self):
        a = self.arsip()
        nama_file = a.file.name
        response = self.client.post(f"/dokumen/{a.pk}/ubah/", {
            "tanggal_surat": "2026-02-02", "nomor": a.nomor, "sifat": "Biasa", "perihal": "Perihal baru",
        })
        self.assertRedirects(response, "/dokumen/")
        a.refresh_from_db()
        self.assertEqual(a.perihal, "Perihal baru")
        self.assertEqual(a.file.name, nama_file)
        self.assertTrue(Aktivitas.objects.filter(aksi="ubah").exists())

    def test_ganti_file_menghapus_file_lama(self):
        a = self.arsip()
        lama = a.file.name
        baru = SimpleUploadedFile("baru.pdf", pdf_surat(nomor="999/1/2026"), "application/pdf")
        self.client.post(f"/dokumen/{a.pk}/ubah/", {"tanggal_surat": "2026-01-01", "nomor": "", "file": baru})
        a.refresh_from_db()
        self.assertNotEqual(a.file.name, lama)
        self.assertFalse(a.file.storage.exists(lama))
        self.assertEqual(a.nomor, "999/1/2026")

    def test_ekstrak_metadata_json(self):
        berkas = SimpleUploadedFile("surat.pdf", pdf_surat(), "application/pdf")
        data = self.client.post("/dokumen/ekstrak/", {"file": berkas}).json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["metadata"]["tanggal_surat"], "2026-01-15")
        self.assertEqual(self.client.post("/dokumen/ekstrak/", {}).status_code, 400)

    def test_lihat_dan_unduh_file(self):
        a = self.arsip()
        inline = self.client.get(f"/dokumen/{a.pk}/file/")
        self.assertEqual(inline["Content-Type"], "application/pdf")
        self.assertTrue(inline["Content-Disposition"].startswith("inline"))
        self.assertEqual(inline["X-Frame-Options"], "SAMEORIGIN")
        inline.close()
        unduh = self.client.get(f"/dokumen/{a.pk}/file/", {"unduh": "1"})
        self.assertTrue(unduh["Content-Disposition"].startswith("attachment"))
        unduh.close()
        self.assertEqual(self.client.get("/dokumen/9999/file/").status_code, 404)

    def test_alur_sampah(self):
        a = self.arsip()
        self.assertEqual(self.client.get(f"/dokumen/{a.pk}/sampah/").status_code, 405)
        self.client.post(f"/dokumen/{a.pk}/sampah/")
        self.assertTrue(Arsip.objects.terhapus().filter(pk=a.pk).exists())
        self.assertEqual(self.client.get(f"/dokumen/{a.pk}/ubah/").status_code, 404)
        self.client.post(f"/sampah/{a.pk}/pulihkan/")
        self.assertTrue(Arsip.objects.aktif().filter(pk=a.pk).exists())

    def test_hapus_permanen_hanya_admin(self):
        a = self.arsip()
        a.pindahkan_ke_sampah()
        self.assertEqual(self.client.post(f"/sampah/{a.pk}/hapus/").status_code, 403)
        self.client.force_login(self.admin)
        self.client.post(f"/sampah/{a.pk}/hapus/")
        self.assertFalse(Arsip.objects.filter(pk=a.pk).exists())
        self.assertTrue(Aktivitas.objects.filter(aksi="hapus").exists())


class AuditTests(BaseTestCase):
    def test_riwayat_masuk_dibatasi_untuk_non_admin(self):
        LoginHistory.objects.create(user=self.user)
        LoginHistory.objects.create(user=self.admin)
        self.client.force_login(self.user)
        self.assertEqual({r.user for r in self.client.get("/riwayat-masuk/").context["riwayat"]}, {self.user})
        self.client.force_login(self.admin)
        semua = {r.user for r in self.client.get("/riwayat-masuk/").context["riwayat"]}
        self.assertEqual(semua, {self.user, self.admin})

    def test_halaman_render(self):
        self.client.force_login(self.user)
        a = self.arsip()
        for url in ["/dashboard/", "/dokumen/", "/dokumen/tambah/", f"/dokumen/{a.pk}/ubah/",
                    "/sampah/", "/aktivitas/", "/riwayat-masuk/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get(reverse("default")).status_code, 302)


class KunciRahasiaTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file_kunci = Path(folder.name) / "data" / "secret_key"

    def test_nilai_env_dipakai(self):
        self.assertEqual(muat_secret_key("kunci-acak-sendiri", debug=False, file_kunci=self.file_kunci),
                         "kunci-acak-sendiri")

    def test_nilai_contoh_ditolak_di_produksi(self):
        for contoh in (KUNCI_DEVELOPMENT, "replace-with-a-long-random-secret"):
            with self.assertRaises(ImproperlyConfigured):
                muat_secret_key(contoh, debug=False, file_kunci=self.file_kunci)

    def test_development_memakai_kunci_tetap(self):
        self.assertEqual(muat_secret_key("", debug=True, file_kunci=self.file_kunci), KUNCI_DEVELOPMENT)
        self.assertFalse(self.file_kunci.exists())

    def test_produksi_tanpa_kunci_membuat_lalu_memakai_ulang_file(self):
        pertama = muat_secret_key(None, debug=False, file_kunci=self.file_kunci)
        self.assertGreaterEqual(len(pertama), 50)
        self.assertEqual(self.file_kunci.read_text(encoding="utf-8"), pertama)
        self.assertEqual(muat_secret_key("  ", debug=False, file_kunci=self.file_kunci), pertama)
