// Halaman kustomisasi motif. Motif dibaca dari <body data-motif="...">
(async function () {
  const KEY = document.body.dataset.motif;
  const $ = (id) => document.getElementById(id);
  const HEX = /^#[0-9a-fA-F]{6}$/;
  // Warna-warna yang ada pada 8 batik (Belut, Balok, Jumput, Lintah,
  // Godong Gedhang, Kotak Angin, Gatotkaca, Daun Pepaya)
  const PALETTE = [
    ["Hitam", "#14171c"], ["Hitam Arang", "#35312d"],
    ["Biru Tua", "#2a5a9e"], ["Biru Tosca", "#1f8fb5"],
    ["Ungu Magenta", "#7b2d7e"], ["Ungu Tua", "#4c2f5e"],
    ["Merah Bata", "#c9533f"], ["Merah Karang", "#dd7178"],
    ["Jingga Bata", "#c9552b"], ["Oranye Kunyit", "#f2a41c"],
    ["Kuning Emas", "#efb412"], ["Kuning Cerah", "#f3e151"],
    ["Hijau Daun", "#33a244"], ["Hijau Pepaya", "#11641f"],
    ["Putih", "#f1f2ee"], ["Krem", "#e8e0c0"],
  ];
  const ORIGINAL = `/api/motifs/${KEY}/image`;
  let cfg, colors, current, blobUrl = null, timer;
  const same = (a, b) => a.toLowerCase() === b.toLowerCase();

  function addSwatch(box, key, name, hex) {
    const b = document.createElement("button");
    b.className = "swatch";
    b.style.background = hex;
    b.title = name;
    b.dataset.hex = hex;
    b.setAttribute("aria-label", name);
    b.onclick = () => choose(key, hex, b);
    box.appendChild(b);
  }

  function buildStep(i, comp) {
    const step = document.createElement("div");
    step.className = "step";
    step.innerHTML = `<div class="num">STEP ${i + 1}</div><h2>${comp.label}</h2><div class="swatches" id="sw-${comp.key}"></div>`;
    $("steps").appendChild(step);
    const box = $("sw-" + comp.key);

    PALETTE.forEach(([name, hex]) => addSwatch(box, comp.key, name, hex));
  }

  // rekomendasi kombinasi warna
  function buildRecs() {
    const list = [{ nama: "Warna Asli", colors: { ...cfg.detected } }, ...cfg.rekomendasi];
    $("recs").innerHTML =
      '<div class="num">REKOMENDASI</div><h2>Kombinasi Warna</h2><div class="recs" id="recGrid"></div>';
    list.forEach((r) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "rec";
      b.dataset.colors = JSON.stringify(r.colors);
      b.innerHTML =
        `<div>${r.nama}</div><div class="strip">` +
        cfg.components.map((c) => `<i style="background:${r.colors[c.key]}" title="${c.label}"></i>`).join("") +
        "</div>";
      b.onclick = () => applyColors(r.colors, r.nama === "Warna Asli");
      $("recGrid").appendChild(b);
    });
  }

  function markActive() {
    cfg.components.forEach((c) => {
      document.querySelectorAll(`#sw-${c.key} .swatch`).forEach((x) => x.classList.remove("active"));
      const m = [...document.querySelectorAll(`#sw-${c.key} .swatch`)].find((x) => same(x.dataset.hex, colors[c.key]));
      if (m) m.classList.add("active");
    });
    document.querySelectorAll(".rec").forEach((el) => {
      const rc = JSON.parse(el.dataset.colors);
      el.classList.toggle("active", cfg.components.every((c) => same(rc[c.key], colors[c.key])));
    });
  }

  function applyColors(map, isOriginal) {
    colors = { ...map };
    markActive();
    if (isOriginal) {
      blobUrl = null;
      $("result").src = ORIGINAL;
      $("status").textContent = "Memakai warna asli foto.";
    } else {
      generate();
    }
  }

  function choose(key, hex, btn) {
    colors[key] = hex;
    markActive();
    generate();
  }

  function generate() {
    clearTimeout(timer);
    $("status").textContent = "Memproses perubahan warna…";
    timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/motifs/${KEY}/generate`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ colors }),
        });
        if (!res.ok) throw new Error("Gagal memproses gambar");
        const blob = await res.blob();
        if (blobUrl) URL.revokeObjectURL(blobUrl);
        blobUrl = URL.createObjectURL(blob);
        $("result").src = blobUrl;
        $("status").textContent = "Preview berhasil diperbarui.";
      } catch (e) {
        $("status").textContent = e.message;
      }
    }, 180);
  }

  $("reset").onclick = () => {
    colors = { ...current };
    blobUrl = null;
    $("result").src = ORIGINAL;
    document.querySelectorAll(".swatch,.rec").forEach((x) => x.classList.remove("active"));
    $("status").textContent = "Kembali ke warna asli.";
  };

  // BELI -> halaman checkout sesuai motif dan warna yang dipilih
  $("buy").onclick = () => {
    location.href = "/checkout?" + new URLSearchParams({ motif: KEY, ...colors }).toString();
  };

  try {
    cfg = await (await fetch(`/api/motifs/${KEY}`)).json();
    current = cfg.detected;
    colors = { ...current };
    buildRecs();
    cfg.components.forEach((c, i) => buildStep(i, c));

    // pulihkan warna dari tombol "Edit Design" di halaman checkout
    const q = new URLSearchParams(location.search);
    const saved = {};
    cfg.components.forEach((c) => (saved[c.key] = q.get(c.key)));
    if (Object.values(saved).every((v) => v && HEX.test(v))) {
      colors = saved;
      markActive();
      generate();
    }
  } catch (e) {
    $("status").textContent = "Gagal memuat data motif.";
  }
})();
