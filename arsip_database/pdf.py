"""Membaca teks dan metadata surat dinas dari file PDF.

Surat dinas Indonesia umumnya memuat baris ``Nomor :``, ``Sifat :``, dan
``Perihal :`` (atau ``Hal :``) di bagian kepala surat, serta tanggal dalam
format ``Semarang, 12 Maret 2026``. Modul ini membaca baris-baris tersebut
dengan regex sederhana. Hasilnya berupa saran; pengguna tetap memeriksanya.
"""
from __future__ import annotations

import contextlib
import logging
import re
from dataclasses import asdict, dataclass
from datetime import date

from pypdf import PdfReader
from pypdf.errors import PdfReadError

logger = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
MAX_TEKS = 200_000  # batas karakter teks yang disimpan untuk pencarian

SIFAT_DIKENAL = ["Amat Rahasia", "Rahasia", "Sangat Segera", "Segera", "Penting", "Khusus", "Biasa"]

BULAN = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6,
    "juli": 7, "agustus": 8, "september": 9, "oktober": 10, "november": 11,
    "nopember": 11, "desember": 12,
}

_LABEL = r"^[ \t]*{label}[ \t]*[:：][ \t]*(?P<isi>.+?)[ \t]*$"
RE_NOMOR = re.compile(_LABEL.format(label=r"Nomor"), re.IGNORECASE | re.MULTILINE)
RE_SIFAT = re.compile(_LABEL.format(label=r"Sifat"), re.IGNORECASE | re.MULTILINE)
RE_PERIHAL = re.compile(_LABEL.format(label=r"(?:Perihal|Hal)"), re.IGNORECASE | re.MULTILINE)
RE_TANGGAL = re.compile(
    r"\b(?P<hari>\d{1,2})[ \t]+(?P<bulan>" + "|".join(BULAN) + r")[ \t]+(?P<tahun>(?:19|20)\d{2})\b",
    re.IGNORECASE,
)
RE_KLASIFIKASI = re.compile(r"^(?P<kode>\d{3}(?:\.\d+)*)\s*/")
# Teks lain yang sering menempel di baris yang sama dengan nomor/perihal.
RE_POTONG = re.compile(r"\s{3,}|\s+(?:Kepada|Yth\.?|Lampiran|Semarang,)\b.*$", re.IGNORECASE)


@dataclass
class MetadataSurat:
    nomor: str = ""
    sifat: str = ""
    perihal: str = ""
    klasifikasi: str = ""
    tanggal_surat: date | None = None

    def as_dict(self):
        data = asdict(self)
        data["tanggal_surat"] = self.tanggal_surat.isoformat() if self.tanggal_surat else ""
        return data


def adalah_pdf(berkas) -> bool:
    """Periksa tanda tangan ``%PDF-`` di awal berkas, bukan hanya ekstensinya."""
    posisi = berkas.tell() if hasattr(berkas, "tell") else 0
    try:
        berkas.seek(0)
        awal = berkas.read(1024)
    finally:
        berkas.seek(posisi)
    return PDF_MAGIC in awal


def baca_teks(berkas, maks_halaman: int | None = None) -> str:
    """Ambil teks dari PDF. Mengembalikan string kosong jika PDF tidak terbaca."""
    try:
        berkas.seek(0)
        reader = PdfReader(berkas)
        if reader.is_encrypted:
            reader.decrypt("")
        halaman = reader.pages if maks_halaman is None else reader.pages[:maks_halaman]
        teks = "\n".join((page.extract_text() or "") for page in halaman)
    except (PdfReadError, ValueError, KeyError, TypeError, OSError, NotImplementedError) as exc:
        logger.warning("Gagal membaca teks PDF: %s", exc)
        return ""
    finally:
        with contextlib.suppress(OSError, ValueError):
            berkas.seek(0)
    return teks[:MAX_TEKS]


def _bersihkan(nilai: str) -> str:
    nilai = RE_POTONG.split(nilai, maxsplit=1)[0]
    return nilai.strip(" \t.,;:-")


def _cari(pola: re.Pattern, teks: str) -> str:
    cocok = pola.search(teks)
    return _bersihkan(cocok.group("isi")) if cocok else ""


def normalkan_sifat(nilai: str) -> str:
    """Cocokkan teks bebas ke salah satu sifat surat yang dikenal."""
    rendah = nilai.lower()
    for sifat in SIFAT_DIKENAL:  # urutan penting: "amat rahasia" sebelum "rahasia"
        if sifat.lower() in rendah:
            return sifat
    return ""


def cari_tanggal(teks: str) -> date | None:
    for cocok in RE_TANGGAL.finditer(teks):
        try:
            return date(int(cocok["tahun"]), BULAN[cocok["bulan"].lower()], int(cocok["hari"]))
        except ValueError:
            continue
    return None


def lengkapi_arsip(arsip, berkas) -> MetadataSurat:
    """Isi teks pencarian dan kolom metadata yang masih kosong dari isi PDF."""
    teks = baca_teks(berkas)
    arsip.isi_teks = teks
    meta = ekstrak_metadata(teks)
    for kolom in ("nomor", "perihal", "klasifikasi"):
        if not getattr(arsip, kolom):
            setattr(arsip, kolom, getattr(meta, kolom))
    if arsip.sifat in ("", "Tidak ada") and meta.sifat:
        arsip.sifat = meta.sifat
    if not arsip.tanggal_surat and meta.tanggal_surat:
        arsip.tanggal_surat = meta.tanggal_surat
    return meta


def ekstrak_metadata(teks: str) -> MetadataSurat:
    nomor_baris = _cari(RE_NOMOR, teks)
    nomor = nomor_baris.split()[0] if nomor_baris else ""
    klasifikasi = ""
    if cocok := RE_KLASIFIKASI.match(nomor):
        klasifikasi = cocok["kode"]
    return MetadataSurat(
        nomor=nomor,
        sifat=normalkan_sifat(_cari(RE_SIFAT, teks)),
        perihal=_cari(RE_PERIHAL, teks)[:200],
        klasifikasi=klasifikasi,
        tanggal_surat=cari_tanggal(teks),
    )
