"""
LANGITAN AI STUDIO - Kustomisasi warna batik (4 motif)
Machine learning: K-Means (OpenCV, ruang warna LAB) memisahkan komponen warna
tiap motif, lalu warna tiap komponen bisa diganti pelanggan.

Struktur:
    app.py                 server
    static/                CSS & JS bersama
    pages/beranda/         halaman utama koleksi (/)
    pages/<motif>/         halaman kustomisasi warna per motif (/belut, /balok, ...)
    pages/checkout/        halaman hasil desain + order (/checkout)

Jalankan:
    pip install -r requirements.txt
    python app.py        ->  http://127.0.0.1:8000
"""
import json
import re
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mockup import DATA, buat_mockup

BASE_DIR = Path(__file__).parent
PAGES_DIR = BASE_DIR / "pages"
ORDERS_PATH = BASE_DIR / "orders.json"
MAX_WIDTH = 1000
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

# Harga per lembar kain 2,15 x 1,10 (Rp) diatur di tiap motif

# Urutan "components" = urutan klaster dari yang TERGELAP ke TERANG.
MOTIFS = {
    "belut": {
        "nama": "Belut",
        "gambar": "batikbelut.jpeg",
        "harga": 165000,
        "deskripsi": "Goresan melengkung terang di atas dasar gelap dengan ciprat halus.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "ciprat", "label": "Warna Ciprat"},
            {"key": "belut", "label": "Warna Belut"},
        ],
    },
    "balok": {
        "nama": "Balok",
        "gambar": "balok.png",
        "harga": 165000,
        "deskripsi": "Balok-balok putih bergaris warna, bertaburan ciprat di dasar gelap.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "ciprat", "label": "Warna Ciprat"},
            {"key": "balok", "label": "Warna Balok"},
        ],
    },
    "jumput": {
        "nama": "Jumput 3 Warna",
        "gambar": "jumput_3_warna.png",
        "harga": 135000,
        "deskripsi": "Teknik jumput tiga warna dengan gradasi ungu, biru, dan bintik halus.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "ungu", "label": "Warna Ungu"},
            {"key": "biru", "label": "Warna Biru"},
            {"key": "bintik", "label": "Warna Bintik"},
        ],
    },
    "lintah": {
        "nama": "Lintah",
        "gambar": "lintah.png",
        "harga": 165000,
        "deskripsi": "Lekuk lintah putih bergaris warna di antara ciprat pada dasar gelap.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "ciprat", "label": "Warna Ciprat"},
            {"key": "lintah", "label": "Warna Lintah"},
        ],
    },
    "godong-gedhang": {
        "nama": "Godong Gedhang",
        "gambar": "godong-gedhang.png",
        "lw": 0.3,
        "harga": 185000,
        "deskripsi": "Daun pisang merah dan kuning di atas dasar biru bertabur bintik putih.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "merah", "label": "Warna Daun Merah"},
            {"key": "bintik", "label": "Warna Bintik"},
            {"key": "kuning", "label": "Warna Daun Kuning"},
        ],
    },
    "kotak-angin": {
        "nama": "Kotak Angin",
        "gambar": "kotak-angin.png",
        "harga": 165000,
        "deskripsi": "Kotak hijau dan sapuan kuning bagai tiupan angin di atas dasar gelap.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "kotak", "label": "Warna Kotak"},
            {"key": "sapuan", "label": "Warna Sapuan"},
            {"key": "garis", "label": "Warna Garis dan Bintik"},
        ],
    },
    "gatotkaca": {
        "nama": "Gatotkaca",
        "gambar": "gatotkaca.png",
        "harga": 185000,
        "deskripsi": "Bintang bersudut tajam bergaris putih di atas dasar gelap dengan ciprat merah.",
        "components": [
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "bintang", "label": "Warna Bintang dan Ciprat"},
            {"key": "garis", "label": "Warna Garis"},
        ],
    },
    "daun-pepaya": {
        "nama": "Daun Pepaya",
        "gambar": "daun-pepaya.png",
        "lw": 0.3,
        "harga": 250000,
        "deskripsi": "Daun pepaya hijau dengan sapuan putih di atas dasar kuning.",
        "components": [
            {"key": "daun", "label": "Warna Daun"},
            {"key": "dasar", "label": "Warna Dasar"},
            {"key": "sapuan", "label": "Warna Sapuan"},
        ],
    },
}

# Rekomendasi kombinasi warna per motif.
# Urutan warna MENGIKUTI urutan "components" motif tersebut.
REKOMENDASI = {
    "belut": [  # dasar, ciprat, belut
        ("Sogan Klasik", ["#3b2a1e", "#b8860b", "#f1e6c8"]),
        ("Hijau Zamrud", ["#123524", "#3f8f5f", "#f4efd9"]),
        ("Marun Emas", ["#5a1428", "#d4a72c", "#f6efe0"]),
        ("Senja Jingga", ["#2a1a2e", "#e0662e", "#f7e8d0"]),
    ],
    "balok": [  # dasar, ciprat, balok
        ("Sogan Emas", ["#2b1d14", "#c98a2b", "#f3ead2"]),
        ("Marun Hangat", ["#4a1020", "#e8a33d", "#f7efe3"]),
        ("Laut Tosca", ["#0e2a3a", "#2fa38a", "#eaf4ef"]),
        ("Hitam Merah", ["#16181b", "#d62828", "#f6f3ea"]),
    ],
    "jumput": [  # dasar, ungu, biru, bintik
        ("Galaksi", ["#130e24", "#7a2a8c", "#2a7fb8", "#e8e0c0"]),
        ("Senja Merah", ["#2a0f14", "#b3243a", "#f08a24", "#fbe9c6"]),
        ("Laut Tosca", ["#0b1f2a", "#1f7a8c", "#6cc5b0", "#e9f5ef"]),
        ("Tropis", ["#10201a", "#2f9e44", "#e4b52b", "#f4efd9"]),
    ],
    "lintah": [  # dasar, ciprat, lintah
        ("Sogan Klasik", ["#2a1c12", "#b5651d", "#f0e3c6"]),
        ("Hutan Emas", ["#10241a", "#c9a227", "#eef0dc"]),
        ("Biru Kuning", ["#0f1b33", "#e0b52b", "#f4f1e6"]),
        ("Marun Krem", ["#4a1424", "#e07a3f", "#f7ecd9"]),
    ],
    "godong-gedhang": [  # dasar, daun merah, bintik, daun kuning
        ("Hijau Daun", ["#1f4d36", "#d9534f", "#f7f1dc", "#f2c230"]),
        ("Sogan Hangat", ["#4a2a1a", "#c0392b", "#f3e5c0", "#e8a317"]),
        ("Ungu Malam", ["#2a1b4d", "#e0527a", "#f6efe9", "#f5d04a"]),
        ("Biru Cerah", ["#0f4c81", "#ff7a59", "#ffffff", "#ffd23f"]),
    ],
    "kotak-angin": [  # dasar, kotak, sapuan, garis
        ("Biru Jingga", ["#14202e", "#2a7fba", "#f08c2e", "#f6f1e6"]),
        ("Marun Tosca", ["#3a0f1c", "#1f9e8f", "#e8b23a", "#f7efe0"]),
        ("Cokelat Hangat", ["#2b2118", "#a0522d", "#e3b873", "#f5ecd8"]),
        ("Ungu Lime", ["#22123d", "#7bc043", "#f2c14e", "#ffffff"]),
    ],
    "gatotkaca": [  # dasar, bintang, garis
        ("Biru Emas", ["#0f1c3a", "#e0b030", "#f6f0dc"]),
        ("Hijau Perunggu", ["#10241a", "#c8782a", "#f2ead0"]),
        ("Marun Putih", ["#3d0f1d", "#e8a03c", "#fbf3e6"]),
        ("Hitam Biru Es", ["#15181d", "#4aa3df", "#eef6fb"]),
    ],
    "daun-pepaya": [  # daun, dasar, sapuan
        ("Terakota", ["#3b5b3a", "#c4673a", "#f6e9d7"]),
        ("Merah Bata", ["#1e5f3c", "#b23a30", "#f4e8d0"]),
        ("Biru Langit", ["#1b4965", "#a9d6e5", "#ffffff"]),
        ("Krem Lembut", ["#0f4c5c", "#f0e1b8", "#ffffff"]),
    ],
}
for _k, _recs in REKOMENDASI.items():
    for _nama, _cols in _recs:
        assert len(_cols) == len(MOTIFS[_k]["components"]), (_k, _nama)
        assert all(HEX_RE.match(c) for c in _cols), (_k, _nama)

app = FastAPI(title="LANGITAN AI STUDIO")


# --------------------------------------------------------------------------
# MACHINE LEARNING: segmentasi K-Means (sekali saat server mulai)
# --------------------------------------------------------------------------
class BatikModel:
    def __init__(self, path: Path, k: int, sigma: float = 14.0, lw: float = 1.0):
        bgr = cv2.imread(str(path))
        if bgr is None:
            raise FileNotFoundError(f"Foto tidak ditemukan: {path}")
        h, w = bgr.shape[:2]
        if w > MAX_WIDTH:
            bgr = cv2.resize(bgr, (MAX_WIDTH, int(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA)
        self.rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        self.k = k
        self.lw = lw  # bobot kecerahan (L): kecil = lebih kebal terhadap gradasi cahaya foto
        self.fit(sigma)

    def fit(self, sigma: float):
        lab = cv2.cvtColor(self.rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        scale = np.array([self.lw, 1.0, 1.0], dtype=np.float32)
        flat = lab.reshape(-1, 3) * scale

        rng = np.random.default_rng(42)
        idx = rng.choice(len(flat), size=min(60000, len(flat)), replace=False)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5)
        _, _, centers = cv2.kmeans(flat[idx], self.k, None, criteria, 8, cv2.KMEANS_PP_CENTERS)

        # urutkan dari tergelap ke terang
        centers = centers[np.argsort(centers[:, 0])]
        lab_centers = centers / scale  # kembali ke skala LAB asli

        # keanggotaan lunak tiap piksel ke tiap klaster (tepi halus)
        d2 = ((flat[:, None, :] - centers[None, :, :]) ** 2).sum(axis=2)
        w = np.exp(-d2 / (2 * sigma ** 2)) + 1e-8
        w /= w.sum(axis=1, keepdims=True)
        self.weights = w.reshape(lab.shape[0], lab.shape[1], self.k).astype(np.float32)

        self.lum = lab[:, :, 0]
        self.center_lum = lab_centers[:, 0]

        rgb_centers = cv2.cvtColor(
            np.clip(lab_centers, 0, 255).astype(np.uint8).reshape(1, self.k, 3), cv2.COLOR_LAB2RGB
        ).reshape(self.k, 3)
        self.center_hex = ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in rgb_centers]

    def recolor(self, targets: list) -> np.ndarray:
        out = np.zeros(self.rgb.shape, dtype=np.float32)
        for k, target in enumerate(targets):
            shade = 1.0 + 0.9 * (self.lum - self.center_lum[k]) / 255.0
            shade = np.clip(shade, 0.7, 1.25)[:, :, None]
            out += self.weights[:, :, k:k + 1] * (target[None, None, :] * shade)
        return np.clip(out, 0, 255).astype(np.uint8)


MODELS = {
    key: BatikModel(PAGES_DIR / key / m["gambar"], len(m["components"]), lw=m.get("lw", 1.0))
    for key, m in MOTIFS.items()
}


def get_motif(key: str) -> dict:
    if key not in MOTIFS:
        raise HTTPException(404, "Motif tidak ditemukan")
    return MOTIFS[key]


def hex_rgb(value: str) -> np.ndarray:
    if not isinstance(value, str) or not HEX_RE.match(value):
        raise HTTPException(400, "Format warna harus #RRGGBB")
    return np.array([int(value[i:i + 2], 16) for i in (1, 3, 5)], dtype=np.float32)


def check_colors(motif: dict, colors: dict) -> list:
    keys = [c["key"] for c in motif["components"]]
    if set(colors) != set(keys):
        raise HTTPException(400, "Komponen warna tidak sesuai motif")
    return [hex_rgb(colors[k]) for k in keys]


# --------------------------------------------------------------------------
# API
# --------------------------------------------------------------------------
def public_config(key: str) -> dict:
    m = MOTIFS[key]
    keys = [c["key"] for c in m["components"]]
    return {
        "key": key,
        "nama": m["nama"],
        "harga": m["harga"],
        "deskripsi": m["deskripsi"],
        "components": m["components"],
        "detected": dict(zip(keys, MODELS[key].center_hex)),
        "rekomendasi": [
            {"nama": nama, "colors": dict(zip(keys, cols))}
            for nama, cols in REKOMENDASI.get(key, [])
        ],
    }


@app.get("/api/motifs")
def list_motifs():
    return [public_config(k) for k in MOTIFS]


@app.get("/api/motifs/{key}")
def motif_config(key: str):
    get_motif(key)
    return public_config(key)


@app.get("/api/motifs/{key}/image")
def motif_image(key: str):
    m = get_motif(key)
    return FileResponse(PAGES_DIR / key / m["gambar"])


class GenerateRequest(BaseModel):
    colors: dict[str, str]


@app.post("/api/motifs/{key}/generate")
def generate(key: str, data: GenerateRequest):
    m = get_motif(key)
    targets = check_colors(m, data.colors)
    result = MODELS[key].recolor(targets)
    ok, buf = cv2.imencode(".jpg", cv2.cvtColor(result, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise HTTPException(500, "Gagal membuat gambar")
    return Response(content=buf.tobytes(), media_type="image/jpeg")


@app.post("/api/mockup/{jenis}")
async def mockup(jenis: str, request: Request):
    data = await request.body()
    if not data or len(data) > 8_000_000:
        raise HTTPException(400, "Gambar kain kosong atau terlalu besar")
    kain = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if kain is None or jenis not in DATA:
        raise HTTPException(400, "Permintaan preview tidak valid")
    ok, buf = cv2.imencode(".jpg", buat_mockup(kain, jenis))
    return Response(content=buf.tobytes(), media_type="image/jpeg")


# --------------------------------------------------------------------------
# ORDER
# --------------------------------------------------------------------------
class OrderRequest(BaseModel):
    motif: str
    nama: str = Field(min_length=2, max_length=80)
    whatsapp: str = Field(min_length=8, max_length=20)
    alamat: str = Field(min_length=8, max_length=300)
    jumlah: int = Field(ge=1, le=100)
    catatan: str = Field(default="", max_length=300)
    colors: dict[str, str]


@app.post("/order")
def order(data: OrderRequest):
    m = get_motif(data.motif)
    check_colors(m, data.colors)
    orders = json.loads(ORDERS_PATH.read_text(encoding="utf-8")) if ORDERS_PATH.exists() else []
    order_id = "LGT-%05d" % (len(orders) + 1)
    record = data.model_dump() | {
        "id": order_id,
        "motif_nama": m["nama"],
        "total": data.jumlah * m["harga"],
        "waktu": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    orders.append(record)
    ORDERS_PATH.write_text(json.dumps(orders, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"id": order_id, "total": record["total"]}


# --------------------------------------------------------------------------
# HALAMAN (satu folder per halaman)
# --------------------------------------------------------------------------
def read_page(name: str) -> str:
    return (PAGES_DIR / name / "index.html").read_text(encoding="utf-8")


@app.get("/", response_class=HTMLResponse)
def beranda():
    return read_page("beranda")


@app.get("/checkout", response_class=HTMLResponse)
def checkout():
    return read_page("checkout")


@app.get("/{motif}", response_class=HTMLResponse)
def halaman_motif(motif: str):
    get_motif(motif)
    return read_page(motif)


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
