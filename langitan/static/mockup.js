// Preview manekin hanya dibuat saat tombol ditekan
(function () {
  const sumber = document.getElementById("result");
  const tombol = document.createElement("div");
  tombol.className = "btns";
  tombol.style.cssText = "display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px";
  const img = document.createElement("img");
  img.alt = "Preview di manekin";
  img.style.display = "none";
  let aktif = null; // tombol yang sedang ditampilkan
  sumber.parentElement.appendChild(img); // tampil di kotak yang sama dengan kain
  sumber.parentElement.after(tombol);

  let urutan = 0;
  function sembunyikan() {
    urutan++;
    aktif = null;
    img.style.display = "none";
    sumber.style.display = "";
    tombol.querySelectorAll("button").forEach((x) => (x.className = "ghost"));
  }

  [["selendang", "Preview"], ["baju", "Koko Pendek"], ["koko_panjang", "Koko Panjang"],
   ["kemeja_pendek", "Kemeja Pendek"], ["kemeja_panjang", "Kemeja Panjang"], ["gamis", "Gamis"]].forEach(([jenis, label]) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "ghost";
    b.textContent = label;
    b.onclick = async () => {
      // ditekan lagi = kembali ke gambar kain
      if (aktif === jenis) return sembunyikan();
      const n = ++urutan;
      const kain = await (await fetch(sumber.src)).blob();
      const res = await fetch(`/api/mockup/${jenis}`, { method: "POST", body: kain });
      if (!res.ok) return;
      const blob = await res.blob();
      if (n !== urutan) return;
      if (img.src) URL.revokeObjectURL(img.src);
      img.src = URL.createObjectURL(blob);
      img.style.display = "block";
      sumber.style.display = "none";
      aktif = jenis;
      tombol.querySelectorAll("button").forEach((x) => (x.className = x === b ? "generate" : "ghost"));
    };
    tombol.appendChild(b);
  });

  // warna berubah: sembunyikan preview lama
  sumber.addEventListener("load", sembunyikan);
})();
