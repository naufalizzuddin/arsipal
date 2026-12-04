/* Arsipal — interaksi antarmuka tanpa dependensi. */
(function () {
  "use strict";

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  /* ---------- Tema terang/gelap ---------- */
  function setTheme(tema) {
    document.documentElement.setAttribute("data-theme", tema);
    try { localStorage.setItem("theme", tema); } catch (e) { /* mode privat */ }
    $$("[data-theme-toggle]").forEach((b) => b.setAttribute("aria-pressed", String(tema === "dark")));
  }
  $$("[data-theme-toggle]").forEach((btn) => {
    btn.setAttribute("aria-pressed", String(document.documentElement.dataset.theme === "dark"));
    btn.addEventListener("click", () =>
      setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark"));
  });

  /* ---------- Sidebar seluler ---------- */
  const tombolMenu = $("[data-open-sidebar]");
  function sidebar(buka) {
    document.body.classList.toggle("sidebar-open", buka);
    if (tombolMenu) tombolMenu.setAttribute("aria-expanded", String(buka));
    if (buka) { const link = $("#sidebar .nav-link"); if (link) link.focus(); }
  }
  if (tombolMenu) tombolMenu.addEventListener("click", () => sidebar(true));
  $$("[data-close-sidebar]").forEach((el) => el.addEventListener("click", () => sidebar(false)));
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && document.body.classList.contains("sidebar-open")) sidebar(false);
  });

  /* ---------- Toast ---------- */
  function tutupToast(toast) {
    toast.classList.add("is-leaving");
    setTimeout(() => toast.remove(), 220);
  }
  $$(".toast").forEach((toast) => {
    let timer = setTimeout(() => tutupToast(toast), toast.classList.contains("toast-error") ? 9000 : 5000);
    toast.addEventListener("mouseenter", () => clearTimeout(timer));
    toast.addEventListener("mouseleave", () => { timer = setTimeout(() => tutupToast(toast), 2500); });
    const btn = $("[data-dismiss-toast]", toast);
    if (btn) btn.addEventListener("click", () => tutupToast(toast));
  });

  /* ---------- Dialog konfirmasi untuk form ber-data-confirm ---------- */
  const dlg = $("#konfirmasi");
  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (!form.matches("[data-confirm]") || form.dataset.confirmed === "1") return;
    if (!dlg || typeof dlg.showModal !== "function") {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
      return;
    }
    e.preventDefault();
    const bahaya = form.dataset.confirmVariant === "danger";
    $("[data-konfirmasi-judul]", dlg).textContent = form.dataset.confirmTitle || "Lanjutkan?";
    $("[data-konfirmasi-pesan]", dlg).textContent = form.dataset.confirm;
    const ok = $("[data-konfirmasi-ok]", dlg);
    ok.textContent = form.dataset.confirmOk || "Ya, lanjutkan";
    ok.className = "btn " + (bahaya ? "btn-danger" : "btn-primary");
    $("[data-konfirmasi-ikon]", dlg).classList.toggle("is-danger", bahaya);
    dlg.returnValue = "";
    dlg.showModal();
    dlg.addEventListener("close", function onClose() {
      dlg.removeEventListener("close", onClose);
      if (dlg.returnValue === "ya") {
        form.dataset.confirmed = "1";
        form.submit();
      }
    });
  });

  /* ---------- Status memuat pada tombol submit ---------- */
  document.addEventListener("submit", (e) => {
    if (e.defaultPrevented) return;
    const btn = e.submitter && e.submitter.matches("[data-loading]") ? e.submitter : $("[data-loading]", e.target);
    if (btn) {
      btn.classList.add("is-loading");
      btn.setAttribute("aria-busy", "true");
      // Nonaktifkan setelah event selesai agar nilai tombol tetap terkirim.
      setTimeout(() => { btn.disabled = true; }, 0);
    }
  });
  window.addEventListener("pageshow", () => $$("[data-loading]").forEach((b) => {
    b.classList.remove("is-loading"); b.disabled = false; b.removeAttribute("aria-busy");
  }));

  /* ---------- Pratinjau PDF ---------- */
  const pratinjau = $("#pratinjau");
  if (pratinjau) {
    const frame = $("[data-pratinjau-frame]", pratinjau);
    document.addEventListener("click", (e) => {
      const link = e.target.closest("a[data-preview]");
      if (!link || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
      // Peramban seluler umumnya tidak bisa menampilkan PDF di iframe.
      if (window.matchMedia("(max-width: 720px)").matches) { link.target = "_blank"; return; }
      e.preventDefault();
      $("[data-pratinjau-judul]", pratinjau).textContent = link.dataset.title || "Pratinjau";
      $("[data-pratinjau-unduh]", pratinjau).href = link.href + "?unduh=1";
      $("[data-pratinjau-tab]", pratinjau).href = link.href;
      frame.src = link.href + "#view=FitH";
      pratinjau.showModal();
    });
    pratinjau.addEventListener("close", () => { frame.src = "about:blank"; });
    pratinjau.addEventListener("click", (e) => { if (e.target === pratinjau) pratinjau.close(); });
  }

  /* ---------- Menu <details>: tutup saat klik di luar / Escape ---------- */
  document.addEventListener("click", (e) => {
    $$("details[data-menu][open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $$("details[data-menu][open]").forEach((d) => { d.open = false; });
  });

  /* ---------- Pencarian: pintasan "/" dan auto-submit filter ---------- */
  document.addEventListener("keydown", (e) => {
    const cari = $("[data-search]");
    if (!cari || e.key !== "/" || e.ctrlKey || e.metaKey) return;
    const tag = (document.activeElement && document.activeElement.tagName) || "";
    if (["INPUT", "TEXTAREA", "SELECT"].includes(tag)) return;
    e.preventDefault();
    cari.focus();
    cari.select();
  });
  $$("[data-autosubmit]").forEach((el) => el.addEventListener("change", () => el.form.requestSubmit()));

  /* ---------- Login: tampilkan sandi & isi akun demo ---------- */
  $$("[data-toggle-password]").forEach((btn) => {
    const input = document.getElementById(btn.dataset.togglePassword);
    btn.addEventListener("click", () => {
      const tampil = input.type === "password";
      input.type = tampil ? "text" : "password";
      btn.setAttribute("aria-pressed", String(tampil));
      btn.setAttribute("aria-label", tampil ? "Sembunyikan kata sandi" : "Tampilkan kata sandi");
      $("use", btn).setAttribute("href", tampil ? "#i-eye-off" : "#i-eye");
    });
  });
  $$("[data-demo-fill]").forEach((btn) => btn.addEventListener("click", () => {
    $("#id_username").value = btn.dataset.username;
    $("#id_password").value = btn.dataset.password;
    $("#id_password").form.requestSubmit();
  }));

  /* ---------- Grafik batang dashboard ---------- */
  const dataGrafik = $("#grafik-data");
  if (dataGrafik) {
    const grafik = JSON.parse(dataGrafik.textContent);
    const elBars = $("[data-chart-bars]");
    const elAxis = $("[data-chart-axis]");
    const elGrid = $("[data-chart-grid]");
    const elTabel = $("[data-chart-table] tbody");
    const namaBulan = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
      "Agustus", "September", "Oktober", "November", "Desember"];

    const skalaRapi = (maks) => {
      if (maks <= 4) return { atas: 4, langkah: 1 };
      const kasar = maks / 4;
      const pangkat = Math.pow(10, Math.floor(Math.log10(kasar)));
      // Jumlah dokumen selalu bilangan bulat, jadi hindari langkah pecahan.
      const langkah = [1, 2, 5, 10].map((m) => Math.max(1, m * pangkat)).find((s) => s >= kasar);
      return { atas: Math.ceil(maks / langkah) * langkah, langkah };
    };

    function gambar(tahun) {
      const nilai = grafik.data[tahun] || new Array(12).fill(0);
      const total = nilai.reduce((a, b) => a + b, 0);
      const maks = Math.max(...nilai);
      const { atas, langkah } = skalaRapi(maks);

      elAxis.innerHTML = "";
      elGrid.innerHTML = "";
      for (let v = 0; v <= atas; v += langkah) {
        const persen = (v / atas) * 100;
        const label = document.createElement("span");
        label.style.bottom = persen + "%";
        label.textContent = v.toLocaleString("id-ID");
        elAxis.appendChild(label);
        if (v > 0) {
          const garis = document.createElement("div");
          garis.className = "chart-grid";
          garis.style.bottom = persen + "%";
          elGrid.appendChild(garis);
        }
      }

      const sudahAda = elBars.children.length === 12;
      nilai.forEach((n, i) => {
        let kol = elBars.children[i];
        if (!sudahAda) {
          kol = document.createElement("div");
          kol.className = "chart-col";
          kol.tabIndex = 0;
          kol.innerHTML = '<div class="chart-tip"></div><span class="chart-value"></span><div class="chart-bar"></div>';
          elBars.appendChild(kol);
        }
        const tinggi = atas ? (n / atas) * 100 : 0;
        const bar = kol.querySelector(".chart-bar");
        bar.style.height = sudahAda ? tinggi + "%" : "0%";
        if (!sudahAda) requestAnimationFrame(() => requestAnimationFrame(() => { bar.style.height = tinggi + "%"; }));
        kol.querySelector(".chart-tip").innerHTML =
          namaBulan[i] + " " + tahun + ": <strong>" + n.toLocaleString("id-ID") + "</strong> dokumen";
        kol.querySelector(".chart-tip").style.bottom = `calc(${tinggi}% + 6px)`;
        const label = kol.querySelector(".chart-value");
        // Label langsung hanya untuk nilai tertinggi; sisanya lewat tooltip.
        const tertinggi = n > 0 && n === maks;
        kol.classList.toggle("is-max", tertinggi);
        label.textContent = tertinggi ? n : "";
        label.style.bottom = tinggi + "%";
        kol.setAttribute("aria-label", `${namaBulan[i]} ${tahun}: ${n} dokumen`);
      });

      elTabel.innerHTML = nilai.map((n, i) => `<tr><td>${namaBulan[i]}</td><td>${n}</td></tr>`).join("");
      const elTahun = $("[data-chart-year]");
      const elTotal = $("[data-chart-total]");
      if (elTahun) elTahun.textContent = tahun;
      if (elTotal) elTotal.textContent = total.toLocaleString("id-ID");
    }

    gambar(grafik.tahun);
    const pilih = $("[data-chart-select]");
    if (pilih) pilih.addEventListener("change", () => gambar(pilih.value));
  }

  /* ---------- Formulir dokumen: dropzone, pratinjau, isi otomatis ---------- */
  const formArsip = $("#form-arsip");
  if (formArsip) {
    const input = $("#id_file", formArsip);
    const zona = $("[data-dropzone]", formArsip);
    const pill = $("[data-file-pill]", formArsip);
    const frame = $("[data-pdf-frame]", formArsip);
    const status = $("[data-extract-status]", formArsip);
    const statusTeks = $("[data-extract-text]", formArsip);
    const maksByte = Number(formArsip.dataset.maxMb || 20) * 1024 * 1024;
    let urlObjek = null;

    const ukuran = (b) => (b < 1024 * 1024 ? (b / 1024).toFixed(0) + " KB" : (b / 1024 / 1024).toFixed(1).replace(".", ",") + " MB");

    function tampilkanStatus(pesan, jenis) {
      status.className = "alert extract-status is-visible alert-" + jenis;
      statusTeks.textContent = pesan;
    }

    ["dragenter", "dragover"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.add("is-dragover"); }));
    ["dragleave", "drop"].forEach((ev) => zona.addEventListener(ev, () => zona.classList.remove("is-dragover")));
    zona.addEventListener("drop", (e) => {
      e.preventDefault();
      if (e.dataTransfer.files.length) {
        const dt = new DataTransfer();
        dt.items.add(e.dataTransfer.files[0]);
        input.files = dt.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });

    input.addEventListener("change", async () => {
      const file = input.files[0];
      if (!file) return;
      const pdf = file.type === "application/pdf" || /\.pdf$/i.test(file.name);
      if (!pdf || file.size > maksByte) {
        tampilkanStatus(!pdf ? "File harus berformat PDF." : `Ukuran file melebihi ${formArsip.dataset.maxMb} MB.`, "error");
        input.value = "";
        return;
      }
      pill.hidden = false;
      $("[data-file-name]", pill).textContent = file.name;
      $("[data-file-meta]", pill).textContent = ukuran(file.size) + " · siap diunggah";
      const unduh = $("[data-file-download]", pill);
      if (unduh) unduh.hidden = true;
      if (urlObjek) URL.revokeObjectURL(urlObjek);
      urlObjek = URL.createObjectURL(file);
      frame.hidden = false;
      frame.src = urlObjek + "#view=FitH";

      tampilkanStatus("Membaca isi PDF…", "info");
      const data = new FormData();
      data.append("file", file);
      try {
        const res = await fetch(formArsip.dataset.ekstrakUrl, {
          method: "POST",
          body: data,
          headers: { "X-CSRFToken": $("[name=csrfmiddlewaretoken]", formArsip).value },
          credentials: "same-origin",
        });
        const hasil = await res.json();
        if (!res.ok || !hasil.ok) throw new Error(hasil.pesan || "Gagal membaca PDF.");
        if (!hasil.ada_teks) {
          tampilkanStatus("PDF tidak memiliki teks (kemungkinan hasil scan). Silakan isi metadata secara manual.", "warning");
          return;
        }
        const terisi = [];
        $$("[data-autofill]", formArsip).forEach((el) => {
          const nilai = hasil.metadata[el.dataset.autofill];
          const kosong = !el.value || (el.tagName === "SELECT" && el.value === "Tidak ada");
          if (nilai && kosong) {
            el.value = nilai;
            if (el.value !== nilai) return; // nilai tidak tersedia di pilihan
            el.classList.add("is-autofilled");
            el.addEventListener("input", () => el.classList.remove("is-autofilled"), { once: true });
            terisi.push(el.closest(".field").querySelector(".label").childNodes[0].textContent.trim().toLowerCase());
          }
        });
        tampilkanStatus(
          terisi.length
            ? "Terisi otomatis dari PDF: " + terisi.join(", ") + ". Periksa kembali sebelum menyimpan."
            : "PDF terbaca, tetapi tidak ada kolom kosong yang bisa diisi otomatis.",
          terisi.length ? "success" : "info"
        );
      } catch (err) {
        tampilkanStatus(err.message || "Gagal membaca PDF.", "error");
      }
    });
  }
})();
