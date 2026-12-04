from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Arsipal — Administrasi"
admin.site.site_title = "Arsipal"
admin.site.index_title = "Pengelolaan data"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("arsip_ui.urls")),
]

handler403 = "arsip_ui.views.galat_403"
handler404 = "arsip_ui.views.galat_404"
handler500 = "arsip_ui.views.galat_500"
