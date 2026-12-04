import re

from django import template
from django.utils.html import conditional_escape, format_html
from django.utils.safestring import mark_safe
from django.utils.text import slugify

register = template.Library()

SIFAT_KELAS = {
    "biasa", "penting", "segera", "sangat-segera", "rahasia", "amat-rahasia", "khusus",
}


@register.simple_tag
def icon(nama, kelas=""):
    """Ikon dari sprite SVG: {% icon "search" "icon-sm" %}"""
    return format_html(
        '<svg class="icon {}" aria-hidden="true" focusable="false"><use href="#i-{}"></use></svg>',
        kelas, nama,
    )


@register.filter
def sifat_kelas(sifat):
    kelas = slugify(sifat or "")
    return f"badge-{kelas}" if kelas in SIFAT_KELAS else "badge-netral"


@register.filter
def inisial(user):
    nama = (user.get_full_name() or user.get_username()) if user else "?"
    bagian = [b for b in nama.split() if b]
    if len(bagian) >= 2:
        return (bagian[0][0] + bagian[1][0]).upper()
    return nama[:2].upper()


@register.filter
def nama_tampil(user):
    if not user:
        return "Pengguna terhapus"
    return user.get_full_name() or user.get_username()


@register.filter(needs_autoescape=True)
def sorot(teks, istilah, autoescape=True):
    """Tandai kata pencarian dengan <mark>, aman dari XSS.

    Pencocokan dilakukan pada teks asli, baru kemudian tiap potongan di-escape.
    Kalau urutannya dibalik, kata seperti "27" atau "amp" bisa cocok di dalam
    entitas HTML (``&#x27;``, ``&amp;``) dan merusak tampilan.
    """
    escape = conditional_escape if autoescape else str
    teks = teks or ""
    pola = "|".join(re.escape(str(k)) for k in (istilah or []) if k)
    if not pola:
        return mark_safe(escape(teks))
    hasil = []
    for i, potongan in enumerate(re.split(f"({pola})", str(teks), flags=re.IGNORECASE)):
        # re.split dengan grup: indeks ganjil adalah bagian yang cocok.
        aman = str(escape(potongan))
        hasil.append(f"<mark>{aman}</mark>" if i % 2 else aman)
    return mark_safe("".join(hasil))


@register.filter
def perangkat(user_agent):
    ua = user_agent or ""
    browser = next((b for k, b in (
        ("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"),
        ("Chrome/", "Chrome"), ("Safari/", "Safari"),
    ) if k in ua), "Peramban lain")
    sistem = next((s for k, s in (
        ("Android", "Android"), ("iPhone", "iOS"), ("iPad", "iPadOS"), ("Windows", "Windows"),
        ("Mac OS", "macOS"), ("Linux", "Linux"),
    ) if k in ua), "")
    return f"{browser} · {sistem}" if sistem else browser


@register.filter
def ukuran_file(byte):
    try:
        byte = int(byte)
    except (TypeError, ValueError):
        return ""
    for satuan in ("B", "KB", "MB", "GB"):
        if byte < 1024 or satuan == "GB":
            return f"{byte:.0f} {satuan}" if satuan == "B" else f"{byte:.1f} {satuan}".replace(".", ",")
        byte /= 1024
    return ""
