from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.core.files.uploadedfile import UploadedFile

from arsip_database.models import Arsip, Sifat
from arsip_database.pdf import adalah_pdf, baca_teks, ekstrak_metadata


class ArsipForm(forms.ModelForm):
    """Formulir tambah/ubah arsip. Saat mengubah, file boleh tidak diganti."""

    class Meta:
        model = Arsip
        fields = ["file", "tanggal_surat", "nomor", "sifat", "klasifikasi", "perihal"]
        widgets = {
            "tanggal_surat": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "nomor": forms.TextInput(attrs={"placeholder": "mis. 005/123/2026", "autocomplete": "off"}),
            "klasifikasi": forms.TextInput(attrs={"placeholder": "mis. 005", "autocomplete": "off"}),
            "perihal": forms.TextInput(attrs={"placeholder": "mis. Undangan Rapat Koordinasi", "autocomplete": "off"}),
            "file": forms.FileInput(attrs={"accept": "application/pdf,.pdf"}),
        }
        help_texts = {
            "klasifikasi": "Kode klasifikasi arsip, biasanya bagian awal nomor surat.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sifat"].choices = [("", "— Pilih sifat surat —")] + [
            (value, label) for value, label in Sifat.choices
        ]
        if self.instance.pk:
            self.fields["file"].required = False
        # Boleh kosong di formulir; dicoba diisi dari PDF lalu divalidasi di clean().
        self.fields["tanggal_surat"].required = False
        self.isi_teks = None

    def clean(self):
        data = super().clean()
        berkas = data.get("file")
        if isinstance(berkas, UploadedFile) and "file" not in self.errors:
            self.isi_teks = baca_teks(berkas)
            meta = ekstrak_metadata(self.isi_teks)
            for kolom in ("nomor", "perihal", "klasifikasi"):
                if not data.get(kolom):
                    data[kolom] = getattr(meta, kolom)
            if data.get("sifat") in ("", None, Sifat.TIDAK_ADA) and meta.sifat:
                data["sifat"] = meta.sifat
            if not data.get("tanggal_surat") and meta.tanggal_surat:
                data["tanggal_surat"] = meta.tanggal_surat
        if not data.get("tanggal_surat") and "tanggal_surat" not in self.errors:
            self.add_error(
                "tanggal_surat", "Tanggal surat wajib diisi (tidak ditemukan otomatis di PDF)."
            )
        return data

    def save(self, commit=True):
        if self.isi_teks is not None:
            self.instance.isi_teks = self.isi_teks
        return super().save(commit)

    def clean_file(self):
        berkas = self.cleaned_data.get("file")
        if not isinstance(berkas, UploadedFile):
            return berkas  # file lama tidak diganti
        batas = settings.ARSIPAL_MAX_UPLOAD_MB * 1024 * 1024
        if berkas.size > batas:
            raise forms.ValidationError(
                f"Ukuran file melebihi batas {settings.ARSIPAL_MAX_UPLOAD_MB} MB."
            )
        if not adalah_pdf(berkas):
            raise forms.ValidationError("File bukan PDF yang valid.")
        return berkas


class FilterArsipForm(forms.Form):
    URUTAN = [
        ("-tanggal_input", "Terbaru diunggah"),
        ("tanggal_input", "Terlama diunggah"),
        ("-tanggal_surat", "Tanggal surat (terbaru)"),
        ("tanggal_surat", "Tanggal surat (terlama)"),
        ("nomor", "Nomor (A–Z)"),
        ("perihal", "Perihal (A–Z)"),
    ]

    q = forms.CharField(required=False, max_length=200, widget=forms.SearchInput(attrs={
        "placeholder": "Cari nomor, perihal, klasifikasi, atau isi dokumen…",
        "autocomplete": "off",
        "aria-label": "Cari dokumen",
    }))
    sifat = forms.ChoiceField(required=False, choices=[("", "Semua sifat")] + list(Sifat.choices))
    dari = forms.DateField(required=False, label="Tanggal surat dari",
                           widget=forms.DateInput(attrs={"type": "date"}))
    sampai = forms.DateField(required=False, label="sampai",
                             widget=forms.DateInput(attrs={"type": "date"}))
    urut = forms.ChoiceField(required=False, choices=URUTAN)

    def clean(self):
        data = super().clean()
        dari, sampai = data.get("dari"), data.get("sampai")
        if dari and sampai and dari > sampai:
            data["dari"], data["sampai"] = sampai, dari
        return data


class LoginForm(AuthenticationForm):
    remember_me = forms.BooleanField(required=False, label="Ingat saya selama 30 hari")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"placeholder": "Nama pengguna", "autofocus": True})
        self.fields["password"].widget.attrs.update({"placeholder": "Kata sandi"})
        self.fields["username"].label = "Nama pengguna"
        self.fields["password"].label = "Kata sandi"
        self.error_messages["invalid_login"] = "Nama pengguna atau kata sandi salah."
