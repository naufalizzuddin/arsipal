import csv
import io
import logging
from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_not_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import CharField, Count, Q
from django.db.models.functions import Cast, Substr
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views import generic
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_POST

from arsip_database.models import Aktivitas, Arsip, LoginHistory, Sifat
from arsip_database.pdf import adalah_pdf, baca_teks, ekstrak_metadata
from arsip_database.signals import ip_klien

from .forms import ArsipForm, FilterArsipForm, LoginForm

logger = logging.getLogger(__name__)

NAMA_BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


# --------------------------------------------------------------------------- #
# Autentikasi
# --------------------------------------------------------------------------- #
class LoginView(auth_views.LoginView):
    template_name = "arsip_ui/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if settings.ARSIPAL_DEMO_MODE:
            ctx["demo_username"] = settings.ARSIPAL_DEMO_USERNAME
            ctx["demo_password"] = settings.ARSIPAL_DEMO_PASSWORD
        return ctx

    def _kunci_cache(self):
        username = (self.request.POST.get("username") or "").strip().lower()
        return f"login-gagal:{ip_klien(self.request)}:{username}"

    def post(self, request, *args, **kwargs):
        gagal = cache.get(self._kunci_cache(), 0)
        if gagal >= settings.ARSIPAL_LOGIN_MAX_GAGAL:
            form = self.get_form()
            form.errors.clear()
            menit = max(1, settings.ARSIPAL_LOGIN_KUNCI_DETIK // 60)
            form.add_error(None, f"Terlalu banyak percobaan gagal. Coba lagi dalam {menit} menit.")
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        cache.delete(self._kunci_cache())
        response = super().form_valid(form)
        self.request.session.set_expiry(
            60 * 60 * 24 * 30 if form.cleaned_data.get("remember_me") else 0
        )
        nama = self.request.user.get_short_name() or self.request.user.get_username()
        messages.success(self.request, f"Selamat datang, {nama}.")
        return response

    def form_invalid(self, form):
        kunci = self._kunci_cache()
        cache.set(kunci, cache.get(kunci, 0) + 1, settings.ARSIPAL_LOGIN_KUNCI_DETIK)
        return super().form_invalid(form)


class LogoutView(auth_views.LogoutView):
    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        messages.info(request, "Anda telah keluar.")
        return response


@login_not_required
def healthz(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


# --------------------------------------------------------------------------- #
# Dashboard
# --------------------------------------------------------------------------- #
class DashboardView(generic.TemplateView):
    template_name = "arsip_ui/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        sekarang = timezone.localtime()
        aktif = Arsip.objects.aktif()

        # Rentang waktu, bukan lookup __date/__month: di SQLite lookup itu memanggil
        # fungsi Python di setiap baris dan tidak bisa memakai index.
        awal_hari = sekarang.replace(hour=0, minute=0, second=0, microsecond=0)
        awal_bulan = awal_hari.replace(day=1)
        ringkasan = Arsip.objects.aggregate(
            total=Count("id", filter=Q(dihapus_pada__isnull=True)),
            hari_ini=Count("id", filter=Q(
                dihapus_pada__isnull=True,
                tanggal_input__gte=awal_hari, tanggal_input__lt=_tambah_hari(awal_hari, 1),
            )),
            bulan_ini=Count("id", filter=Q(
                dihapus_pada__isnull=True,
                tanggal_input__gte=awal_bulan, tanggal_input__lt=_awal_bulan_berikut(awal_bulan),
            )),
            sampah=Count("id", filter=Q(dihapus_pada__isnull=False)),
        )

        per_sifat = {
            baris["sifat"]: baris["jumlah"]
            for baris in aktif.values("sifat").annotate(jumlah=Count("id"))
        }
        sifat_list = []
        for nilai, label in Sifat.choices:
            jumlah = per_sifat.pop(nilai, 0)
            if nilai == Sifat.TIDAK_ADA:
                jumlah += per_sifat.pop("", 0)
            if jumlah:
                sifat_list.append({"nilai": nilai, "label": label, "jumlah": jumlah})
        # Nilai lama di luar pilihan baku tetap dihitung.
        lainnya = sum(per_sifat.values())
        if lainnya:
            sifat_list.append({"nilai": "", "label": "Lainnya", "jumlah": lainnya})
        sifat_list.sort(key=lambda s: -s["jumlah"])
        total = ringkasan["total"] or 1
        for s in sifat_list:
            s["persen"] = round(s["jumlah"] * 100 / total)

        per_bulan = {}
        # Kelompokkan per "YYYY-MM" dari teks tanggal. ExtractYear/ExtractMonth di SQLite
        # memanggil fungsi Python untuk setiap baris, jauh lebih lambat untuk arsip besar.
        for baris in (
            aktif.annotate(tahun_bulan=Substr(Cast("tanggal_surat", CharField()), 1, 7))
            .values("tahun_bulan").annotate(jumlah=Count("id"))
        ):
            tahun, bulan = baris["tahun_bulan"].split("-")
            per_bulan.setdefault(str(int(tahun)), [0] * 12)[int(bulan) - 1] = baris["jumlah"]
        tahun_list = sorted(per_bulan, reverse=True)
        tahun_aktif = str(sekarang.year) if str(sekarang.year) in per_bulan else (tahun_list[0] if tahun_list else "")

        ctx.update(
            ringkasan=ringkasan,
            sifat_list=sifat_list,
            grafik={"bulan": NAMA_BULAN, "data": per_bulan, "tahun": tahun_aktif},
            tahun_list=tahun_list,
            tahun_aktif=tahun_aktif,
            terbaru=aktif.select_related("diunggah_oleh").defer("isi_teks")[:5],
            aktivitas=Aktivitas.objects.select_related("pengguna", "arsip").defer("arsip__isi_teks")[:6],
            sapaan=_sapaan(sekarang.hour),
        )
        return ctx


def _tambah_hari(awal, hari):
    """Tengah malam lokal `hari` hari setelah `awal`, aman dari pergantian zona waktu."""
    tanggal = awal.date() + timedelta(days=hari)
    return timezone.make_aware(datetime.combine(tanggal, time.min), awal.tzinfo)


def _awal_bulan_berikut(awal_bulan):
    tahun, bulan = divmod(awal_bulan.month, 12)
    return timezone.make_aware(datetime(awal_bulan.year + tahun, bulan + 1, 1), awal_bulan.tzinfo)


def _sapaan(jam):
    if jam < 11:
        return "Selamat pagi"
    if jam < 15:
        return "Selamat siang"
    if jam < 18:
        return "Selamat sore"
    return "Selamat malam"


# --------------------------------------------------------------------------- #
# Daftar, pencarian & ekspor dokumen
# --------------------------------------------------------------------------- #
def filter_arsip(queryset, params):
    """Terapkan filter pencarian. Mengembalikan (queryset, form, istilah_cari)."""
    form = FilterArsipForm(params or None)
    istilah = []
    if not form.is_valid():
        return queryset, form, istilah
    data = form.cleaned_data
    if q := data.get("q", "").strip():
        istilah = q.split()[:8]
        for kata in istilah:
            queryset = queryset.filter(
                Q(nomor__icontains=kata) | Q(perihal__icontains=kata)
                | Q(klasifikasi__icontains=kata) | Q(sifat__icontains=kata)
                | Q(isi_teks__icontains=kata)
            )
    if sifat := data.get("sifat"):
        queryset = queryset.filter(sifat=sifat)
    if dari := data.get("dari"):
        queryset = queryset.filter(tanggal_surat__gte=dari)
    if sampai := data.get("sampai"):
        queryset = queryset.filter(tanggal_surat__lte=sampai)  # inklusif
    urut = data.get("urut") or "-tanggal_input"
    return queryset.order_by(urut, "-id"), form, istilah


def _cuplikan(teks, istilah, lebar=70):
    """Potongan isi dokumen di sekitar kata yang dicari."""
    rendah = teks.lower()
    for kata in istilah:
        posisi = rendah.find(kata.lower())
        if posisi >= 0:
            awal, akhir = max(0, posisi - lebar), posisi + len(kata) + lebar
            potongan = " ".join(teks[awal:akhir].split())
            return ("…" if awal else "") + potongan + ("…" if akhir < len(teks) else "")
    return ""


class DokumenListView(generic.ListView):
    template_name = "arsip_ui/dokumen/daftar.html"
    context_object_name = "dokumen"
    paginate_by = 15

    def get_queryset(self):
        qs = Arsip.objects.aktif().select_related("diunggah_oleh").defer("isi_teks")
        qs, self.filter_form, self.istilah = filter_arsip(qs, self.request.GET)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        halaman = ctx["page_obj"].object_list
        if self.istilah:
            # Isi teks hanya diambil untuk dokumen di halaman ini.
            teks = dict(Arsip.objects.filter(pk__in=[d.pk for d in halaman]).values_list("pk", "isi_teks"))
            for d in halaman:
                kolom = f"{d.nomor} {d.perihal} {d.klasifikasi}".lower()
                if not all(k.lower() in kolom for k in self.istilah):
                    d.cuplikan = _cuplikan(teks.get(d.pk, ""), self.istilah)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(
            filter_form=self.filter_form,
            istilah=self.istilah,
            ada_filter=any(self.request.GET.get(k) for k in ("q", "sifat", "dari", "sampai")),
            query_tanpa_halaman=params.urlencode(),
            total_aktif=Arsip.objects.aktif().count(),
        )
        return ctx


def _aman_untuk_spreadsheet(nilai):
    """Cegah formula injection saat file dibuka di Excel/Sheets."""
    nilai = "" if nilai is None else str(nilai)
    return "'" + nilai if nilai[:1] in ("=", "+", "-", "@", "\t", "\r") else nilai


def ekspor_dokumen(request):
    qs, _, _ = filter_arsip(
        Arsip.objects.aktif().select_related("diunggah_oleh").defer("isi_teks"), request.GET
    )
    header = ["No", "Tanggal Surat", "Nomor", "Klasifikasi", "Perihal", "Sifat",
              "Tanggal Input", "Diunggah Oleh", "Nama File"]

    def baris():
        for i, a in enumerate(qs.iterator(), start=1):
            yield [
                i, a.tanggal_surat, a.nomor, a.klasifikasi, a.perihal, a.sifat,
                timezone.localtime(a.tanggal_input).replace(tzinfo=None),
                a.diunggah_oleh.get_username() if a.diunggah_oleh else "", a.nama_file,
            ]

    nama = f"arsipal-{timezone.localdate():%Y%m%d}"
    if request.GET.get("format") == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter

        wb = Workbook()
        ws = wb.active
        ws.title = "Arsip"
        ws.append(header)
        for b in baris():
            ws.append([_aman_untuk_spreadsheet(v) if isinstance(v, str) else v for v in b])
        for sel in ws[1]:
            sel.font = Font(bold=True, color="FFFFFF")
            sel.fill = PatternFill("solid", fgColor="1D4ED8")
            sel.alignment = Alignment(vertical="center")
        lebar = [5, 14, 24, 12, 48, 14, 18, 16, 32]
        for i, w in enumerate(lebar, start=1):
            ws.column_dimensions[get_column_letter(i)].width = w
        for sel in ws["B"][1:]:
            sel.number_format = "dd/mm/yyyy"
        for sel in ws["G"][1:]:
            sel.number_format = "dd/mm/yyyy hh:mm"
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        buffer = io.BytesIO()
        wb.save(buffer)
        response = HttpResponse(
            buffer.getvalue(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = f'attachment; filename="{nama}.xlsx"'
        return response

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{nama}.csv"'
    response.write("﻿")  # BOM agar Excel membaca UTF-8 dengan benar
    writer = csv.writer(response)
    writer.writerow(header)
    for b in baris():
        writer.writerow([_aman_untuk_spreadsheet(v) for v in b])
    return response


# --------------------------------------------------------------------------- #
# Tambah, ubah, hapus
# --------------------------------------------------------------------------- #
class ArsipFormMixin:
    model = Arsip
    form_class = ArsipForm
    template_name = "arsip_ui/dokumen/form.html"
    success_url = reverse_lazy("daftar_dokumen")

    def form_invalid(self, form):
        messages.error(self.request, "Dokumen belum tersimpan. Periksa kembali isian yang ditandai.")
        return super().form_invalid(form)


class TambahDokumenView(ArsipFormMixin, generic.CreateView):
    def form_valid(self, form):
        form.instance.diunggah_oleh = self.request.user
        response = super().form_valid(form)
        Aktivitas.catat(self.request.user, Aktivitas.Aksi.UNGGAH, self.object)
        messages.success(self.request, f"Dokumen “{self.object}” berhasil ditambahkan.")
        if "simpan_lagi" in self.request.POST:
            return redirect("tambah_dokumen")
        return response


class UbahDokumenView(ArsipFormMixin, generic.UpdateView):
    def get_queryset(self):
        return Arsip.objects.aktif()

    def form_valid(self, form):
        file_lama = None
        if "file" in form.changed_data:
            file_lama = Arsip.objects.get(pk=self.object.pk).file
        response = super().form_valid(form)
        if file_lama and file_lama.name != self.object.file.name:
            file_lama.storage.delete(file_lama.name)
        Aktivitas.catat(self.request.user, Aktivitas.Aksi.UBAH, self.object)
        messages.success(self.request, f"Perubahan pada “{self.object}” berhasil disimpan.")
        return response


@require_POST
def ekstrak_metadata_view(request):
    """Baca metadata dari PDF yang dipilih, sebelum formulir disimpan."""
    berkas = request.FILES.get("file")
    if not berkas:
        return JsonResponse({"ok": False, "pesan": "Tidak ada file."}, status=400)
    if berkas.size > settings.ARSIPAL_MAX_UPLOAD_MB * 1024 * 1024 or not adalah_pdf(berkas):
        return JsonResponse({"ok": False, "pesan": "File bukan PDF yang valid."}, status=400)
    teks = baca_teks(berkas, maks_halaman=2)
    meta = ekstrak_metadata(teks)
    return JsonResponse({"ok": True, "ada_teks": bool(teks.strip()), "metadata": meta.as_dict()})


@xframe_options_sameorigin
def file_dokumen(request, pk):
    arsip = get_object_or_404(Arsip, pk=pk)
    try:
        berkas = arsip.file.open("rb")
    except FileNotFoundError:
        raise Http404("File dokumen tidak ditemukan.") from None
    return FileResponse(
        berkas,
        as_attachment=request.GET.get("unduh") == "1",
        filename=arsip.nama_file,
        content_type="application/pdf",
    )


@require_POST
def pindahkan_ke_sampah(request, pk):
    arsip = get_object_or_404(Arsip.objects.aktif(), pk=pk)
    arsip.pindahkan_ke_sampah()
    Aktivitas.catat(request.user, Aktivitas.Aksi.SAMPAH, arsip)
    messages.success(request, f"“{arsip}” dipindahkan ke sampah. Anda masih bisa memulihkannya.")
    return redirect("daftar_dokumen")


class SampahView(generic.ListView):
    template_name = "arsip_ui/sampah.html"
    context_object_name = "dokumen"
    paginate_by = 20

    def get_queryset(self):
        return Arsip.objects.terhapus().defer("isi_teks").order_by("-dihapus_pada")


@require_POST
def pulihkan_dokumen(request, pk):
    arsip = get_object_or_404(Arsip.objects.terhapus(), pk=pk)
    arsip.pulihkan()
    Aktivitas.catat(request.user, Aktivitas.Aksi.PULIHKAN, arsip)
    messages.success(request, f"“{arsip}” berhasil dipulihkan.")
    return redirect("sampah")


@require_POST
def hapus_permanen(request, pk):
    if not request.user.is_staff:
        raise PermissionDenied("Hanya admin yang dapat menghapus permanen.")
    arsip = get_object_or_404(Arsip.objects.terhapus(), pk=pk)
    Aktivitas.catat(request.user, Aktivitas.Aksi.HAPUS, arsip)
    nama = str(arsip)
    arsip.hapus_permanen()
    messages.success(request, f"“{nama}” dihapus permanen.")
    return redirect("sampah")


# --------------------------------------------------------------------------- #
# Audit
# --------------------------------------------------------------------------- #
class AktivitasView(generic.ListView):
    template_name = "arsip_ui/aktivitas.html"
    context_object_name = "aktivitas"
    paginate_by = 25

    def get_queryset(self):
        return Aktivitas.objects.select_related("pengguna", "arsip")


class RiwayatMasukView(generic.ListView):
    template_name = "arsip_ui/riwayat_masuk.html"
    context_object_name = "riwayat"
    paginate_by = 25

    def get_queryset(self):
        qs = LoginHistory.objects.select_related("user")
        return qs if self.request.user.is_staff else qs.filter(user=self.request.user)


# --------------------------------------------------------------------------- #
# Halaman galat
# --------------------------------------------------------------------------- #
def _galat(request, status, judul, pesan):
    return render(request, "arsip_ui/galat.html",
                  {"status": status, "judul": judul, "pesan": pesan}, status=status)


@login_not_required
def galat_403(request, exception=None):
    return _galat(request, 403, "Akses ditolak", "Anda tidak memiliki izin untuk tindakan ini.")


@login_not_required
def galat_404(request, exception=None):
    return _galat(request, 404, "Halaman tidak ditemukan", "Alamat yang Anda buka tidak ada atau sudah dipindahkan.")


@login_not_required
def galat_500(request):
    return _galat(request, 500, "Terjadi kesalahan", "Ada masalah di server. Silakan coba beberapa saat lagi.")


def beranda(request):
    return redirect(reverse("dashboard"))
