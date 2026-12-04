from django.conf import settings


def arsipal(request):
    """Nilai global untuk semua template."""
    ctx = {
        "INSTANSI": settings.ARSIPAL_INSTANSI,
        "DEMO_MODE": settings.ARSIPAL_DEMO_MODE,
        "MAX_UPLOAD_MB": settings.ARSIPAL_MAX_UPLOAD_MB,
    }
    if getattr(request, "user", None) and request.user.is_authenticated:
        from arsip_database.models import Arsip

        ctx["jumlah_sampah"] = Arsip.objects.terhapus().count()
    return ctx
