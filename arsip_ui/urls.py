from django.urls import path

from . import views

urlpatterns = [
    path("", views.beranda, name="default"),
    path("healthz/", views.healthz, name="healthz"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("dokumen/", views.DokumenListView.as_view(), name="daftar_dokumen"),
    path("dokumen/ekspor/", views.ekspor_dokumen, name="ekspor_dokumen"),
    path("dokumen/tambah/", views.TambahDokumenView.as_view(), name="tambah_dokumen"),
    path("dokumen/ekstrak/", views.ekstrak_metadata_view, name="ekstrak_metadata"),
    path("dokumen/<int:pk>/ubah/", views.UbahDokumenView.as_view(), name="ubah_dokumen"),
    path("dokumen/<int:pk>/file/", views.file_dokumen, name="file_dokumen"),
    path("dokumen/<int:pk>/sampah/", views.pindahkan_ke_sampah, name="pindahkan_ke_sampah"),
    path("sampah/", views.SampahView.as_view(), name="sampah"),
    path("sampah/<int:pk>/pulihkan/", views.pulihkan_dokumen, name="pulihkan_dokumen"),
    path("sampah/<int:pk>/hapus/", views.hapus_permanen, name="hapus_permanen"),
    path("aktivitas/", views.AktivitasView.as_view(), name="aktivitas"),
    path("riwayat-masuk/", views.RiwayatMasukView.as_view(), name="login_history"),
]
