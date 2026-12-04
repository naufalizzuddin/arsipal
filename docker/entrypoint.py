"""Siapkan penyimpanan dan skema database sebelum menjalankan aplikasi."""
import os
import subprocess
import sys
from pathlib import Path


def env_bool(nama):
    return os.getenv(nama, "").strip().lower() in ("true", "1", "yes", "on")


def manage(*args):
    subprocess.run([sys.executable, "manage.py", *args], check=True)


def main():
    Path(os.getenv("DATABASE_PATH", "/app/data/db.sqlite3")).parent.mkdir(parents=True, exist_ok=True)
    Path(os.getenv("MEDIA_ROOT", "/app/dokumen")).mkdir(parents=True, exist_ok=True)
    manage("migrate", "--noinput")

    # Mode demo: isi surat contoh sekali saja (perintahnya idempoten).
    if env_bool("ARSIPAL_DEMO_MODE") and os.getenv("ARSIPAL_DEMO_PASSWORD"):
        manage("seed_demo")

    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
