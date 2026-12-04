from django.apps import AppConfig


class ArsipDatabaseConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "arsip_database"
    verbose_name = "Arsip"

    def ready(self):
        from . import signals  # noqa: F401  (mendaftarkan receiver sinyal login)
