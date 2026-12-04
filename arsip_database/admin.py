from django.contrib import admin

from .models import Aktivitas, Arsip, LoginHistory


@admin.register(Arsip)
class ArsipAdmin(admin.ModelAdmin):
    list_display = ("nomor", "perihal", "sifat", "tanggal_surat", "diunggah_oleh", "tanggal_input", "dihapus_pada")
    list_filter = ("sifat", "tanggal_surat", "dihapus_pada")
    search_fields = ("nomor", "perihal", "klasifikasi")
    date_hierarchy = "tanggal_surat"
    readonly_fields = ("tanggal_input", "diperbarui_pada", "isi_teks")


@admin.register(Aktivitas)
class AktivitasAdmin(admin.ModelAdmin):
    list_display = ("waktu", "pengguna", "aksi", "keterangan")
    list_filter = ("aksi", "pengguna")
    search_fields = ("keterangan",)


@admin.register(LoginHistory)
class LoginHistoryAdmin(admin.ModelAdmin):
    list_display = ("user", "login_time", "ip_address")
    list_filter = ("user", "login_time")
