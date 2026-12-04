import io
import tempfile
from datetime import date

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from .demo import buat_pdf_surat
from .models import Aktivitas, Arsip, LoginHistory
from .pdf import adalah_pdf, baca_teks, cari_tanggal, ekstrak_metadata, normalkan_sifat


class EkstraksiPdfTests(TestCase):
    def test_metadata_surat_dibaca_lengkap(self):
        pdf = buat_pdf_surat(
            nomor="005/123/03/2026", perihal="Undangan Rapat Koordinasi Musrenbang",
            sifat="Amat Rahasia", tanggal=date(2026, 3, 12),
        )
        meta = ekstrak_metadata(baca_teks(io.BytesIO(pdf)))
        self.assertEqual(meta.nomor, "005/123/03/2026")
        # Perihal multi-kata tidak lagi terpotong di kata pertama.
        self.assertEqual(meta.perihal, "Undangan Rapat Koordinasi Musrenbang")
        # "Amat Rahasia" tidak tertukar menjadi "Rahasia".
        self.assertEqual(meta.sifat, "Amat Rahasia")
        self.assertEqual(meta.klasifikasi, "005")
        self.assertEqual(meta.tanggal_surat, date(2026, 3, 12))

    def test_label_hal_dan_teks_menempel(self):
        teks = "Nomor : 470/88/2025   Semarang, 3 Januari 2025\nHal: Permohonan Data   Kepada Yth. Lurah"
        meta = ekstrak_metadata(teks)
        self.assertEqual(meta.nomor, "470/88/2025")
        self.assertEqual(meta.perihal, "Permohonan Data")
        self.assertEqual(meta.tanggal_surat, date(2025, 1, 3))

    def test_normalisasi_sifat_dan_tanggal(self):
        self.assertEqual(normalkan_sifat("SANGAT SEGERA"), "Sangat Segera")
        self.assertEqual(normalkan_sifat("rahasia"), "Rahasia")
        self.assertEqual(normalkan_sifat("-"), "")
        self.assertIsNone(cari_tanggal("31 Februari 2026"))
        self.assertEqual(cari_tanggal("Semarang, 5 Nopember 2024"), date(2024, 11, 5))

    def test_file_bukan_pdf_dan_pdf_rusak(self):
        self.assertFalse(adalah_pdf(io.BytesIO(b"MZ\x90\x00 bukan pdf")))
        self.assertTrue(adalah_pdf(io.BytesIO(b"%PDF-1.7 ...")))
        self.assertEqual(baca_teks(io.BytesIO(b"%PDF-1.7 rusak")), "")


class ArsipModelTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)

    def buat_arsip(self, **kwargs):
        arsip = Arsip(tanggal_surat=date(2026, 1, 1), **kwargs)
        arsip.file.save("uji.pdf", ContentFile(buat_pdf_surat(nomor="1/1/2026", perihal="Uji")), save=False)
        arsip.save()
        return arsip

    def test_sampah_pulihkan_dan_hapus_permanen(self):
        arsip = self.buat_arsip(nomor="1/1/2026")
        nama = arsip.file.name
        arsip.pindahkan_ke_sampah()
        self.assertFalse(Arsip.objects.aktif().exists())
        self.assertTrue(Arsip.objects.terhapus().exists())
        arsip.pulihkan()
        self.assertTrue(Arsip.objects.aktif().exists())
        arsip.hapus_permanen()
        self.assertFalse(Arsip.objects.exists())
        self.assertFalse(arsip.file.storage.exists(nama))

    def test_aktivitas_tetap_ada_setelah_dokumen_dihapus(self):
        arsip = self.buat_arsip(nomor="9/9/2026", perihal="Uji jejak")
        Aktivitas.catat(None, Aktivitas.Aksi.UNGGAH, arsip)
        arsip.hapus_permanen()
        log = Aktivitas.objects.get()
        self.assertIsNone(log.arsip)
        self.assertIn("9/9/2026", log.keterangan)


class SeedDemoTests(TestCase):
    def setUp(self):
        self.media = tempfile.TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        override = override_settings(MEDIA_ROOT=self.media.name)
        override.enable()
        self.addCleanup(override.disable)

    def test_seed_demo_membuat_data_dan_bisa_diulang(self):
        call_command("seed_demo", jumlah=12, password="sandi-demo-uji", stdout=io.StringIO())
        demo = get_user_model().objects.get(username="demo")
        self.assertTrue(demo.check_password("sandi-demo-uji"))
        self.assertEqual(Arsip.objects.count(), 12)
        self.assertTrue(Arsip.objects.exclude(isi_teks="").exists())
        self.assertTrue(LoginHistory.objects.exists())

        # Tanpa --reset tidak menggandakan data.
        call_command("seed_demo", jumlah=12, stdout=io.StringIO())
        self.assertEqual(Arsip.objects.count(), 12)
        call_command("seed_demo", jumlah=5, reset=True, stdout=io.StringIO())
        self.assertEqual(Arsip.objects.count(), 5)

    def test_reset_tidak_menyentuh_dokumen_asli(self):
        asli = Arsip(tanggal_surat=date(2026, 1, 1), nomor="ASLI")
        asli.file.save("asli.pdf", ContentFile(b"%PDF-1.4"), save=False)
        asli.save()
        call_command("seed_demo", jumlah=3, stdout=io.StringIO())
        call_command("seed_demo", jumlah=3, reset=True, stdout=io.StringIO())
        self.assertTrue(Arsip.objects.filter(nomor="ASLI").exists())
