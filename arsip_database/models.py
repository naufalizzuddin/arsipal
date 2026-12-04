import os

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone


class Sifat(models.TextChoices):
    BIASA = "Biasa", "Biasa"
    PENTING = "Penting", "Penting"
    SEGERA = "Segera", "Segera"
    SANGAT_SEGERA = "Sangat Segera", "Sangat Segera"
    RAHASIA = "Rahasia", "Rahasia"
    AMAT_RAHASIA = "Amat Rahasia", "Amat Rahasia"
    KHUSUS = "Khusus", "Khusus"
    TIDAK_ADA = "Tidak ada", "Tidak ada"


class ArsipQuerySet(models.QuerySet):
    def aktif(self):
        return self.filter(dihapus_pada__isnull=True)

    def terhapus(self):
        return self.filter(dihapus_pada__isnull=False)


class Arsip(models.Model):
    tanggal_input = models.DateTimeField("tanggal input", auto_now_add=True, db_index=True)
    diperbarui_pada = models.DateTimeField("diperbarui pada", auto_now=True)
    tanggal_surat = models.DateField("tanggal surat", db_index=True)
    nomor = models.CharField(max_length=200, blank=True, db_index=True)
    sifat = models.CharField(max_length=200, blank=True, choices=Sifat.choices)
    klasifikasi = models.CharField(max_length=200, blank=True)
    perihal = models.CharField(max_length=200, blank=True)
    file = models.FileField(
        upload_to="arsip/%Y/%m/",
        validators=[FileExtensionValidator(allowed_extensions=["pdf"])],
    )
    isi_teks = models.TextField(
        "isi teks", blank=True, editable=False,
        help_text="Teks hasil ekstraksi PDF, dipakai untuk pencarian isi dokumen.",
    )
    diunggah_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="arsip_diunggah", verbose_name="diunggah oleh",
    )
    dihapus_pada = models.DateTimeField("dihapus pada", null=True, blank=True, db_index=True)

    objects = ArsipQuerySet.as_manager()

    class Meta:
        verbose_name = "arsip"
        verbose_name_plural = "arsip"
        ordering = ["-tanggal_input"]
        indexes = [
            # Hampir semua query memfilter dokumen aktif (dihapus_pada IS NULL) lalu
            # mengurutkan/menyaring berdasarkan tanggal_input. Tanpa index gabungan,
            # SQLite memakai index dihapus_pada lalu mengurutkan seluruh baris.
            models.Index(fields=["dihapus_pada", "tanggal_input"], name="arsip_aktif_input_idx"),
        ]

    def __str__(self):
        return self.nomor or self.perihal or self.nama_file

    @property
    def nama_file(self):
        return os.path.basename(self.file.name) if self.file else ""

    @property
    def di_sampah(self):
        return self.dihapus_pada is not None

    def pindahkan_ke_sampah(self):
        self.dihapus_pada = timezone.now()
        self.save(update_fields=["dihapus_pada"])

    def pulihkan(self):
        self.dihapus_pada = None
        self.save(update_fields=["dihapus_pada"])

    def hapus_permanen(self):
        storage, nama = self.file.storage, self.file.name
        self.delete()
        if nama:
            storage.delete(nama)


class Aktivitas(models.Model):
    class Aksi(models.TextChoices):
        UNGGAH = "unggah", "mengunggah"
        UBAH = "ubah", "mengubah"
        SAMPAH = "sampah", "memindahkan ke sampah"
        PULIHKAN = "pulihkan", "memulihkan"
        HAPUS = "hapus", "menghapus permanen"

    pengguna = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="aktivitas"
    )
    aksi = models.CharField(max_length=20, choices=Aksi.choices)
    arsip = models.ForeignKey(
        Arsip, null=True, blank=True, on_delete=models.SET_NULL, related_name="aktivitas"
    )
    keterangan = models.CharField(
        max_length=255, blank=True,
        help_text="Ringkasan dokumen saat aksi terjadi, tetap ada walau dokumen dihapus.",
    )
    waktu = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        verbose_name_plural = "aktivitas"
        ordering = ["-waktu"]

    def __str__(self):
        return f"{self.pengguna} {self.get_aksi_display()} {self.keterangan}"

    @classmethod
    def catat(cls, pengguna, aksi, arsip):
        return cls.objects.create(
            pengguna=pengguna, aksi=aksi, arsip=arsip,
            keterangan=f"{arsip.nomor or '(tanpa nomor)'} — {arsip.perihal or arsip.nama_file}"[:255],
        )


class LoginHistory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    login_time = models.DateTimeField(default=timezone.now, db_index=True)
    ip_address = models.GenericIPAddressField("alamat IP", null=True, blank=True)
    user_agent = models.CharField("perangkat", max_length=255, blank=True)

    class Meta:
        verbose_name = "riwayat masuk"
        verbose_name_plural = "riwayat masuk"
        ordering = ["-login_time"]

    def __str__(self):
        return f"{self.user} masuk pada {self.login_time:%Y-%m-%d %H:%M}"
