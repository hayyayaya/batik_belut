"""
LANGITAN AI STUDIO - Kustomisasi warna batik motif Belut
Machine learning: K-Means clustering (OpenCV) di ruang warna LAB
untuk memisahkan 3 komponen motif: DASAR, CIPRAT, BELUT.

Jalankan:
    pip install -r requirements.txt
    python app.py
Buka: http://127.0.0.1:8000
"""
import io
from pathlib import Path

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel

BASE_DIR = Path(__file__).parent
IMAGE_PATH = BASE_DIR / "batikbelut.jpeg"
MAX_WIDTH = 1000

app = FastAPI(title="LANGITAN AI STUDIO")


# --------------------------------------------------------------------------
# 1. MACHINE LEARNING: segmentasi warna dengan K-Means (dijalankan sekali)
# --------------------------------------------------------------------------
class BatikModel:
    def __init__(self, path: Path):
        bgr = cv2.imread(str(path))
        if bgr is None:
            raise FileNotFoundError(f"Foto tidak ditemukan: {path}")
        h, w = bgr.shape[:2]
        if w > MAX_WIDTH:
            bgr = cv2.resize(bgr, (MAX_WIDTH, int(h * MAX_WIDTH / w)), interpolation=cv2.INTER_AREA)
        self.rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        self.fit()

    def fit(self):
        lab = cv2.cvtColor(self.rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
        flat = lab.reshape(-1, 3)

        # Latih K-Means (k=3) pada sampel piksel
        rng = np.random.default_rng(42)
        idx = rng.choice(len(flat), size=min(60000, len(flat)), replace=False)
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 40, 0.5)
        _, _, centers = cv2.kmeans(flat[idx], 3, None, criteria, 5, cv2.KMEANS_PP_CENTERS)

        # Beri makna tiap klaster berdasarkan kecerahan (L):
        # tergelap = dasar, tengah = ciprat, terang = belut
        order = np.argsort(centers[:, 0])
        self.centers = centers[order]  # [dasar, ciprat, belut]

        # Keanggotaan lunak (soft membership) tiap piksel ke tiap klaster,
        # supaya tepi goresan & titik ciprat halus dan tidak bergerigi.
        d2 = ((flat[:, None, :] - self.centers[None, :, :]) ** 2).sum(axis=2)
        sigma = 14.0
        w = np.exp(-d2 / (2 * sigma ** 2)) + 1e-8
        w /= w.sum(axis=1, keepdims=True)
        self.weights = w.reshape(lab.shape[0], lab.shape[1], 3).astype(np.float32)

        # Variasi terang-gelap asli agar tekstur kuas tetap terlihat
        self.lum = lab[:, :, 0]
        self.center_lum = self.centers[:, 0]

        centers_rgb = cv2.cvtColor(
            self.centers.astype(np.uint8).reshape(1, 3, 3), cv2.COLOR_LAB2RGB
        ).reshape(3, 3)
        self.center_hex = ["#%02x%02x%02x" % tuple(int(v) for v in c) for c in centers_rgb]

    def recolor(self, dasar: np.ndarray, ciprat: np.ndarray, belut: np.ndarray) -> np.ndarray:
        targets = [dasar, ciprat, belut]
        out = np.zeros(self.rgb.shape, dtype=np.float32)
        for k, target in enumerate(targets):
            # shade: selisih kecerahan piksel terhadap pusat klaster
            shade = 1.0 + 0.45 * (self.lum - self.center_lum[k]) / 255.0 * 2.0
            shade = np.clip(shade, 0.7, 1.25)[:, :, None]
            out += self.weights[:, :, k:k + 1] * (target[None, None, :] * shade)
        return np.clip(out, 0, 255).astype(np.uint8)


model = BatikModel(IMAGE_PATH)


# --------------------------------------------------------------------------
# 2. API
# --------------------------------------------------------------------------
class ColorRequest(BaseModel):
    dasar: str
    ciprat: str
    belut: str


def hex_rgb(value: str) -> np.ndarray:
    value = value.lstrip("#")
    if len(value) != 6:
        raise HTTPException(400, "Format warna harus #RRGGBB")
    try:
        return np.array([int(value[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32)
    except ValueError:
        raise HTTPException(400, "Format warna harus #RRGGBB")


@app.get("/", response_class=HTMLResponse)
def home():
    return (BASE_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/original")
def original():
    return FileResponse(IMAGE_PATH)


@app.get("/segments")
def segments():
    """Warna dominan hasil K-Means pada foto asli."""
    return {"dasar": model.center_hex[0], "ciprat": model.center_hex[1], "belut": model.center_hex[2]}


@app.post("/generate")
def generate(data: ColorRequest):
    result = model.recolor(hex_rgb(data.dasar), hex_rgb(data.ciprat), hex_rgb(data.belut))
    ok, buf = cv2.imencode(".png", cv2.cvtColor(result, cv2.COLOR_RGB2BGR))
    if not ok:
        raise HTTPException(500, "Gagal membuat gambar")
    return Response(content=buf.tobytes(), media_type="image/png")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
