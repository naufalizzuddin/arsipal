"""Isi database dengan surat contoh agar aplikasi bisa langsung dicoba.

    python manage.py seed_demo --password rahasia123
    python manage.py seed_demo --reset          # ganti data demo lama

Hanya dokumen milik akun demo yang dihapus saat --reset; data asli aman.
"""
import random
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from arsip_database.demo import buat_pdf_surat
from arsip_database.models import Aktivitas, Arsip, LoginHistory
from arsip_database.pdf import baca_teks

PENGGUNA_TAMBAHAN = [("sekretariat", "Rina", "Sekretariat"), ("pelayanan", "Budi", "Pelayanan")]

SURAT = [
    ("005", "Undangan Rapat Koordinasi Musrenbang Kelurahan", "Lurah se-Kecamatan Sukamaju"),
    ("005", "Undangan Sosialisasi Program Kampung Tematik", "Ketua RW se-Kelurahan Mekarsari"),
    ("005", "Undangan Peringatan Hari Jadi Kota", "Camat Sukamaju"),
    ("470", "Permohonan Data Kependudukan Semester I", "Kepala Dinas Kependudukan"),
    ("474", "Permohonan Penerbitan Surat Keterangan Domisili", "Camat Sukamaju"),
    ("800", "Laporan Rekapitulasi Kehadiran Pegawai", "Sekretaris Daerah"),
    ("900", "Pengajuan Anggaran Kegiatan Posyandu Balita", "Kepala Badan Keuangan Daerah"),
    ("045", "Penyampaian Laporan Pengelolaan Kearsipan Triwulan", "Kepala Dinas Kearsipan"),
    ("440", "Pelaksanaan Imunisasi Massal Tingkat Kelurahan", "Kepala Puskesmas Sukamaju"),
    ("300", "Permohonan Pengamanan Kegiatan Car Free Day", "Kapolsek Sukamaju"),
    ("510", "Pendataan Pelaku UMKM Wilayah Kecamatan", "Lurah se-Kecamatan Sukamaju"),
    ("660", "Pelaksanaan Kerja Bakti Pembersihan Saluran Air", "Ketua LPMK se-Kecamatan Sukamaju"),
    ("094", "Surat Perintah Perjalanan Dinas ke Ibu Kota Provinsi", "Kasi Pemerintahan"),
    ("027", "Permintaan Pengadaan Alat Tulis Kantor", "Kasubag Umum dan Kepegawaian"),
    ("460", "Penyaluran Bantuan Sosial bagi Warga Lanjut Usia", "Kepala Dinas Sosial"),
    ("823", "Usulan Kenaikan Pangkat Pegawai Periode Oktober", "Kepala BKPP"),
    ("360", "Kesiapsiagaan Menghadapi Musim Hujan dan Banjir", "Lurah se-Kecamatan Sukamaju"),
    ("420", "Pendaftaran Lomba Kebersihan Sekolah Tingkat Kecamatan", "Kepala Sekolah se-Kecamatan"),
    ("590", "Pengukuran Ulang Batas Tanah Fasilitas Umum", "Kepala Kantor Pertanahan"),
    ("870", "Pemberitahuan Jadwal Pelatihan Aplikasi Persuratan Elektronik", "Seluruh Pegawai Kecamatan"),
]

PARAGRAF = [
    "Berdasarkan hasil koordinasi sebelumnya, kegiatan ini perlu segera dilaksanakan dengan "
    "melibatkan seluruh unsur kelurahan, tokoh masyarakat, dan perangkat RT/RW setempat.",
    "Mohon kehadiran Bapak/Ibu atau perwakilan yang ditunjuk tepat waktu, dengan membawa "
    "data pendukung yang diperlukan sesuai format terlampir.",
    "Laporan disampaikan paling lambat tujuh hari kerja setelah surat ini diterima melalui "
    "subbagian umum atau surel resmi kecamatan.",
    "Pelaksanaan kegiatan tetap memperhatikan ketertiban umum dan kebersihan lingkungan.",
]

SIFAT_BOBOT = [("Biasa", 46), ("Penting", 20), ("Segera", 14), ("Sangat Segera", 5),
               ("Rahasia", 8), ("Amat Rahasia", 3), ("Khusus", 4)]


class Command(BaseCommand):
    help = "Membuat akun demo dan surat contoh (PDF asli berisi teks)."

    def add_arguments(self, parser):
        parser.add_argument("--jumlah", type=int, default=72)
        parser.add_argument("--username", default=settings.ARSIPAL_DEMO_USERNAME)
        parser.add_argument("--password", default=settings.ARSIPAL_DEMO_PASSWORD or None,
                            help="Kata sandi akun demo (bawaan: ARSIPAL_DEMO_PASSWORD).")
        parser.add_argument("--reset", action="store_true", help="Hapus data demo lama dahulu.")
        parser.add_argument("--seed", type=int, default=2026)

    @transaction.atomic
    def handle(self, *args, **opt):
        rng = random.Random(opt["seed"])
        User = get_user_model()

        demo, dibuat = User.objects.get_or_create(
            username=opt["username"], defaults={"first_name": "Demo", "last_name": "Arsipal"}
        )
        if opt["password"]:
            demo.set_password(opt["password"])
            demo.save()
        elif dibuat:
            demo.set_unusable_password()
            demo.save()
            self.stdout.write(self.style.WARNING(
                "Akun demo dibuat tanpa kata sandi. Jalankan lagi dengan --password untuk bisa login."
            ))
        pengguna = [demo]
        for username, depan, belakang in PENGGUNA_TAMBAHAN:
            u, baru = User.objects.get_or_create(
                username=username, defaults={"first_name": depan, "last_name": belakang}
            )
            if baru:
                u.set_unusable_password()
                u.save()
            pengguna.append(u)

        milik_demo = Arsip.objects.filter(diunggah_oleh__in=pengguna)
        if milik_demo.exists():
            if not opt["reset"]:
                self.stdout.write(
                    f"Data demo sudah ada ({milik_demo.count()} dokumen). Pakai --reset untuk membuat ulang."
                )
                return
            for arsip in milik_demo:
                arsip.hapus_permanen()
            Aktivitas.objects.filter(pengguna__in=pengguna).delete()
            LoginHistory.objects.filter(user__in=pengguna).delete()

        sekarang = timezone.localtime()
        hari_ini = sekarang.date()
        sifat_pilihan = [s for s, _ in SIFAT_BOBOT]
        sifat_bobot = [b for _, b in SIFAT_BOBOT]
        nomor_urut = rng.randint(100, 300)

        for i in range(opt["jumlah"]):
            klas, perihal, kepada = rng.choice(SURAT)
            # Sebaran ~20 bulan, lebih rapat di bulan-bulan terakhir.
            mundur = int(rng.triangular(0, 600, 0)) if i >= 4 else 0
            tanggal_surat = hari_ini - timedelta(days=mundur + rng.randint(0, 3))
            tanggal_input = timezone.make_aware(datetime.combine(
                min(tanggal_surat + timedelta(days=rng.randint(0, 4)), hari_ini),
                time(rng.randint(7, 15), rng.randint(0, 59)),
            ))
            if tanggal_input > sekarang:
                tanggal_input = sekarang - timedelta(minutes=rng.randint(5, 240))
            nomor_urut += rng.randint(1, 6)
            nomor = f"{klas}/{nomor_urut}/{tanggal_surat:%m}/{tanggal_surat.year}"
            sifat = rng.choices(sifat_pilihan, sifat_bobot)[0]
            pdf = buat_pdf_surat(
                nomor=nomor, perihal=perihal, sifat=sifat, tanggal=tanggal_surat, kepada=kepada,
                isi=[f"Sehubungan dengan {perihal.lower()}, bersama ini kami sampaikan hal-hal berikut."]
                + rng.sample(PARAGRAF, 2)
                + ["Demikian untuk menjadi perhatian. Atas kerja samanya kami ucapkan terima kasih."],
            )
            pengunggah = rng.choices(pengguna, [3, 2, 2])[0]
            arsip = Arsip(
                tanggal_surat=tanggal_surat, nomor=nomor, sifat=sifat, klasifikasi=klas,
                perihal=perihal, diunggah_oleh=pengunggah,
            )
            berkas = ContentFile(pdf, name=f"{klas}-{nomor_urut}-{perihal[:40].lower().replace(' ', '-')}.pdf")
            arsip.isi_teks = baca_teks(berkas)
            arsip.file.save(berkas.name, berkas, save=False)
            arsip.save()
            Arsip.objects.filter(pk=arsip.pk).update(tanggal_input=tanggal_input, diperbarui_pada=tanggal_input)
            a = Aktivitas.catat(pengunggah, Aktivitas.Aksi.UNGGAH, arsip)
            Aktivitas.objects.filter(pk=a.pk).update(waktu=tanggal_input)

        # Beberapa perubahan & dokumen di sampah agar log aktivitas terlihat hidup.
        semua = list(Arsip.objects.filter(diunggah_oleh__in=pengguna).order_by("-tanggal_input"))
        for arsip in semua[2:6]:
            a = Aktivitas.catat(rng.choice(pengguna), Aktivitas.Aksi.UBAH, arsip)
            Aktivitas.objects.filter(pk=a.pk).update(waktu=arsip.tanggal_input + timedelta(hours=2))
        for arsip in semua[-3:]:
            arsip.pindahkan_ke_sampah()
            Aktivitas.catat(rng.choice(pengguna), Aktivitas.Aksi.SAMPAH, arsip)

        for hari in range(12, 0, -1):
            for u in rng.sample(pengguna, rng.randint(1, 3)):
                LoginHistory.objects.create(
                    user=u, ip_address=f"192.168.1.{rng.randint(10, 60)}",
                    user_agent=rng.choice([
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0",
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Firefox/132.0",
                        "Mozilla/5.0 (Linux; Android 14) Chrome/130.0 Mobile",
                    ]),
                    login_time=sekarang - timedelta(days=hari, hours=rng.randint(0, 8)),
                )

        self.stdout.write(self.style.SUCCESS(
            f"{opt['jumlah']} surat contoh dibuat untuk akun '{demo.username}'."
        ))
