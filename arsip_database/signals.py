from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import LoginHistory


def ip_klien(request):
    """Alamat IP klien. X-Forwarded-For hanya dipakai jika proxy dipercaya."""
    from django.conf import settings

    if getattr(settings, "ARSIPAL_TRUST_PROXY", False):
        diteruskan = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if diteruskan:
            return diteruskan.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR") or None


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    LoginHistory.objects.create(
        user=user,
        ip_address=ip_klien(request) if request else None,
        user_agent=(request.META.get("HTTP_USER_AGENT", "") if request else "")[:255],
    )
