"""Pembuat PDF surat contoh untuk data demo dan pengujian.

PDF dibuat langsung dengan pypdf (tanpa dependensi tambahan) dan berisi teks
asli, sehingga bisa dibaca oleh fitur ekstraksi metadata dan pencarian isi.
Semua surat jelas ditandai sebagai contoh, bukan surat resmi.
"""
from __future__ import annotations

import io
import textwrap
from datetime import date

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

BULAN_ID = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
            "Agustus", "September", "Oktober", "November", "Desember"]

LEBAR, TINGGI = 595, 842  # A4 dalam point
KIRI = 64


def _esc(teks: str) -> str:
    teks = teks.encode("latin-1", "replace").decode("latin-1")
    return teks.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def format_tanggal(tgl: date) -> str:
    return f"{tgl.day} {BULAN_ID[tgl.month - 1]} {tgl.year}"


class _Kanvas:
    def __init__(self):
        self.ops: list[str] = []

    def teks(self, x, y, isi, ukuran=11, tebal=False):
        font = "/F2" if tebal else "/F1"
        self.ops.append(f"BT {font} {ukuran} Tf {x:.1f} {y:.1f} Td ({_esc(isi)}) Tj ET")

    def tengah(self, y, isi, ukuran=11, tebal=False):
        lebar_kira = len(isi) * ukuran * (0.58 if tebal else 0.52)
        self.teks((LEBAR - lebar_kira) / 2, y, isi, ukuran, tebal)

    def garis(self, x1, y1, x2, y2, tebal=1.0, abu=0.0):
        self.ops.append(f"{abu} G {tebal} w {x1} {y1} m {x2} {y2} l S")

    def bytes(self) -> bytes:
        return "\n".join(self.ops).encode("latin-1")


def buat_pdf_surat(
    *, nomor: str, perihal: str, sifat: str = "Biasa", tanggal: date | None = None,
    pengirim: str = "KECAMATAN SUKAMAJU", kota: str = "Kota Contoh",
    kepada: str = "Lurah se-Kecamatan Sukamaju", isi: list[str] | None = None,
    penandatangan: str = "CAMAT SUKAMAJU", lampiran: str = "-",
) -> bytes:
    tanggal = tanggal or date.today()
    isi = isi or [
        f"Sehubungan dengan {perihal.lower()}, bersama ini kami sampaikan hal-hal "
        "sebagai berikut untuk menjadi perhatian dan ditindaklanjuti sebagaimana mestinya.",
        "Demikian surat ini kami sampaikan. Atas perhatian dan kerja samanya, kami ucapkan terima kasih.",
    ]
    k = _Kanvas()
    y = TINGGI - 70
    k.tengah(y, f"PEMERINTAH {kota.upper()}", 13, True)
    k.tengah(y - 18, pengirim, 15, True)
    k.tengah(y - 34, "Jl. Contoh Raya No. 1, Telp. (000) 123456", 9)
    k.garis(KIRI, y - 44, LEBAR - KIRI, y - 44, 2)
    k.garis(KIRI, y - 48, LEBAR - KIRI, y - 48, 0.6)

    y -= 80
    k.teks(LEBAR - KIRI - 170, y, f"{kota}, {format_tanggal(tanggal)}")
    y -= 26
    for label, nilai in (("Nomor", nomor), ("Sifat", sifat), ("Lampiran", lampiran), ("Perihal", perihal)):
        k.teks(KIRI, y, label)
        k.teks(KIRI + 62, y, f": {nilai}", tebal=(label == "Perihal"))
        y -= 16

    y -= 14
    k.teks(KIRI, y, "Kepada")
    k.teks(KIRI, y - 15, f"Yth. {kepada}")
    k.teks(KIRI, y - 30, "di Tempat")
    y -= 62

    for paragraf in isi:
        for baris in textwrap.wrap(paragraf, 88):
            k.teks(KIRI + 24, y, baris, 10.5)
            y -= 15
        y -= 8

    y -= 20
    k.teks(LEBAR - KIRI - 200, y, penandatangan, tebal=True)
    k.teks(LEBAR - KIRI - 200, y - 64, "NAMA PEJABAT CONTOH", tebal=True)
    k.garis(LEBAR - KIRI - 200, y - 67, LEBAR - KIRI - 60, y - 67, 0.6)
    k.teks(LEBAR - KIRI - 200, y - 80, "NIP. 19800101 200001 1 001", 9)

    k.garis(KIRI, 52, LEBAR - KIRI, 52, 0.4, 0.6)
    k.tengah(38, "Dokumen contoh untuk demo Arsipal - bukan surat resmi.", 8)

    writer = PdfWriter()
    page = writer.add_blank_page(width=LEBAR, height=TINGGI)

    def font(nama):
        return DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject(nama),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        })

    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/F1"): font("/Helvetica"),
            NameObject("/F2"): font("/Helvetica-Bold"),
        })
    })
    konten = DecodedStreamObject()
    konten.set_data(k.bytes())
    page[NameObject("/Contents")] = writer._add_object(konten)
    writer.add_metadata({"/Title": perihal, "/Producer": "Arsipal demo"})
    keluaran = io.BytesIO()
    writer.write(keluaran)
    return keluaran.getvalue()
