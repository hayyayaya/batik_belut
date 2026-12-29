"""Preview 2D: motif batik ditempel pada foto manekin (selendang / kemeja)."""
from pathlib import Path

import cv2
import numpy as np

FOTO = Path(__file__).parent / "foto"
# lebar 1 ulangan motif dalam piksel foto asli; kecilkan = motif lebih kecil
LEBAR_POLA = {"selendang": 340, "baju": 560, "koko_panjang": 560,
              "kemeja_pendek": 560, "kemeja_panjang": 560, "gamis": 460}
TINGGI_HASIL = 1000


def _muat(jenis):
    """Dipanggil sekali: siapkan foto, mask, dan bayangan kain."""
    foto = cv2.imread(str(FOTO / f"{jenis}.png"))
    mask = cv2.imread(str(FOTO / f"mask_{jenis}.png"), cv2.IMREAD_GRAYSCALE)
    if foto is None or mask is None:
        raise FileNotFoundError(f"Foto/mask {jenis} tidak ditemukan")
    s = TINGGI_HASIL / foto.shape[0]
    foto = cv2.resize(foto, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    mask = cv2.resize(mask, (foto.shape[1], foto.shape[0]), interpolation=cv2.INTER_AREA)
    alfa = cv2.GaussianBlur(mask, (3, 3), 0).astype(np.float32)[:, :, None] / 255
    abu = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY).astype(np.float32)
    putih = np.percentile(abu[mask > 127], 90)
    # pangkat > 1 mempertegas lipatan dan jahitan
    detail = 1 + 4 * (abu - cv2.GaussianBlur(abu, (0, 0), 3)) / 255
    bayang = (np.clip(abu / putih, 0, 1.08) ** 1.8 * np.clip(detail, 0.6, 1.4))[:, :, None]
    return foto.astype(np.float32) * (1 - alfa), alfa * bayang, int(LEBAR_POLA[jenis] * s)


DATA = {jenis: _muat(jenis) for jenis in LEBAR_POLA}


def _ulang(t, h, w):
    """Ulangi motif tanpa dicerminkan; tepi antar-ulangan dilebur agar tidak bergaris."""
    th, tw = t.shape[:2]
    o = max(2, min(th, tw) // 12)  # lebar daerah leburan
    def jalur(n):
        r = np.ones(n, np.float32)
        r[:o] = np.linspace(0.01, 1, o)
        r[-o:] = r[:o][::-1]
        return r
    bobot = np.outer(jalur(th), jalur(tw))[:, :, None]
    isi = t.astype(np.float32) * bobot
    total = np.zeros((h + th, w + tw, 3), np.float32)
    jumlah = np.zeros((h + th, w + tw, 1), np.float32)
    for y in range(0, h, th - o):
        for x in range(0, w, tw - o):
            total[y:y+th, x:x+tw] += isi
            jumlah[y:y+th, x:x+tw] += bobot
    return total[:h, :w] / jumlah[:h, :w]


def buat_mockup(bgr, jenis):
    latar, bobot, lebar = DATA[jenis]
    h, w = bobot.shape[:2]
    t = cv2.resize(bgr, (lebar, int(bgr.shape[0] * lebar / bgr.shape[1])), interpolation=cv2.INTER_AREA)
    kain = _ulang(t, h, w)
    return cv2.convertScaleAbs(latar + kain * bobot)
