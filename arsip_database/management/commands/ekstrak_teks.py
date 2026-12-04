"""Baca ulang teks PDF untuk dokumen lama agar bisa dicari berdasarkan isinya.

    python manage.py ekstrak_teks            # hanya yang teksnya masih kosong
    python manage.py ekstrak_teks --semua    # proses ulang semua dokumen
"""
from django.core.management.base import BaseCommand

from arsip_database.models import Arsip
from arsip_database.pdf import baca_teks


class Command(BaseCommand):
    help = "Mengisi kolom isi_teks dari file PDF yang sudah tersimpan."

    def add_arguments(self, parser):
        parser.add_argument("--semua", action="store_true")

    def handle(self, *args, **opt):
        qs = Arsip.objects.all() if opt["semua"] else Arsip.objects.filter(isi_teks="")
        berhasil = kosong = hilang = 0
        for arsip in qs.iterator():
            try:
                with arsip.file.open("rb") as berkas:
                    teks = baca_teks(berkas)
            except FileNotFoundError:
                hilang += 1
                continue
            Arsip.objects.filter(pk=arsip.pk).update(isi_teks=teks)
            if teks.strip():
                berhasil += 1
            else:
                kosong += 1
        self.stdout.write(self.style.SUCCESS(
            f"Selesai: {berhasil} berisi teks, {kosong} tanpa teks (kemungkinan hasil scan), "
            f"{hilang} file tidak ditemukan."
        ))
