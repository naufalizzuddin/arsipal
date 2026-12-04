"""Pengaturan Django untuk Arsipal.

Semua nilai yang berbeda antar lingkungan dibaca dari environment variable,
lihat ``.env.example``.
"""
import os
import sys
from pathlib import Path

from django.contrib.messages import constants as messages

from arsip.kunci import muat_secret_key

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(nama, bawaan=False):
    return os.getenv(nama, str(bawaan)).strip().lower() in ("true", "1", "yes", "on")


def env_list(nama, bawaan=""):
    return [item.strip() for item in os.getenv(nama, bawaan).split(",") if item.strip()]


TESTING = len(sys.argv) > 1 and sys.argv[1] == "test"

DEBUG = env_bool("DJANGO_DEBUG", True)
DATABASE_PATH = Path(os.getenv("DATABASE_PATH", str(BASE_DIR / "db.sqlite3")))
# Tanpa DJANGO_SECRET_KEY, produksi memakai kunci acak yang disimpan di samping database.
SECRET_KEY = muat_secret_key(
    os.getenv("DJANGO_SECRET_KEY"),
    debug=DEBUG or TESTING,
    file_kunci=os.getenv("DJANGO_SECRET_KEY_FILE", str(DATABASE_PATH.parent / "secret_key")),
)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,web")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "arsip_database.apps.ArsipDatabaseConfig",
    "arsip_ui.apps.ArsipUiConfig",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.humanize",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Semua halaman wajib login, kecuali view bertanda @login_not_required.
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "arsip.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "arsip_ui.context_processors.arsipal",
            ],
        },
    },
]

WSGI_APPLICATION = "arsip.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATABASE_PATH,
        "OPTIONS": {
            "timeout": 20,
            # WAL membuat pembacaan tidak terblokir saat ada penulisan.
            "init_command": "PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
            "transaction_mode": "IMMEDIATE",
        },
    }
}

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "arsipal"}
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", str(BASE_DIR / "dokumen")))

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        # Nama file ber-hash + gzip/brotli; aman di-cache browser selamanya.
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not (DEBUG or TESTING)
        else "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Unggahan
ARSIPAL_MAX_UPLOAD_MB = int(os.getenv("ARSIPAL_MAX_UPLOAD_MB", "20"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# Proteksi login: kunci sementara setelah beberapa kali gagal.
ARSIPAL_LOGIN_MAX_GAGAL = int(os.getenv("ARSIPAL_LOGIN_MAX_GAGAL", "5"))
ARSIPAL_LOGIN_KUNCI_DETIK = int(os.getenv("ARSIPAL_LOGIN_KUNCI_DETIK", "900"))
ARSIPAL_TRUST_PROXY = env_bool("ARSIPAL_TRUST_PROXY")

# Mode demo (untuk demo publik): tampilkan akun demo di halaman login.
ARSIPAL_DEMO_MODE = env_bool("ARSIPAL_DEMO_MODE")
ARSIPAL_DEMO_USERNAME = os.getenv("ARSIPAL_DEMO_USERNAME", "demo")
ARSIPAL_DEMO_PASSWORD = os.getenv("ARSIPAL_DEMO_PASSWORD", "")
ARSIPAL_INSTANSI = os.getenv("ARSIPAL_INSTANSI", "Kecamatan Banyumanik")

# Sesi & cookie
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

# Aktifkan saat aplikasi dilayani lewat HTTPS (mis. di belakang reverse proxy).
if env_bool("DJANGO_SECURE_COOKIES"):
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0"))

MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"
MESSAGE_TAGS = {
    messages.DEBUG: "info",
    messages.INFO: "info",
    messages.SUCCESS: "success",
    messages.WARNING: "warning",
    messages.ERROR: "error",
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"standar": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "standar"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "arsip_database": {"level": os.getenv("ARSIPAL_LOG_LEVEL", "INFO")},
        "arsip_ui": {"level": os.getenv("ARSIPAL_LOG_LEVEL", "INFO")},
    },
}
