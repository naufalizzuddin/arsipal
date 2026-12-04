"""Menentukan DJANGO_SECRET_KEY dengan aman.

Urutan:
1. ``DJANGO_SECRET_KEY`` dari environment, asalkan bukan nilai contoh yang
   diketahui publik (ditolak saat ``DEBUG`` mati).
2. Mode development/test: kunci development tetap.
3. Produksi tanpa kunci: dibaca dari file, atau dibuat acak sekali lalu disimpan
   di file tersebut (di Docker berada di volume data, jadi tetap sama setelah
   container di-rebuild dan dipakai bersama oleh ``docker compose exec``).
"""
import os
import secrets
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

KUNCI_DEVELOPMENT = "arsipal-local-development-only"
# Nilai yang tertulis di repositori; siapa pun bisa memakainya untuk memalsukan sesi.
KUNCI_PUBLIK = {KUNCI_DEVELOPMENT, "replace-with-a-long-random-secret"}


def muat_secret_key(nilai_env, debug, file_kunci):
    nilai_env = (nilai_env or "").strip()
    if nilai_env:
        if nilai_env in KUNCI_PUBLIK and not debug:
            raise ImproperlyConfigured(
                "DJANGO_SECRET_KEY masih memakai nilai contoh. Kosongkan agar dibuat otomatis, "
                "atau isi dengan nilai acak: "
                'python -c "import secrets; print(secrets.token_urlsafe(50))"'
            )
        return nilai_env
    if debug:
        return KUNCI_DEVELOPMENT
    return _baca_atau_buat(Path(file_kunci))


def _baca_atau_buat(path):
    try:
        kunci = path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        kunci = ""
    if kunci:
        return kunci
    path.parent.mkdir(parents=True, exist_ok=True)
    kunci = secrets.token_urlsafe(50)
    try:
        # "x": gagal jika proses lain (mis. worker Gunicorn) lebih dulu membuatnya.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()
    with os.fdopen(fd, "w", encoding="utf-8") as berkas:
        berkas.write(kunci)
    return kunci
