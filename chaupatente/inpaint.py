"""Tapado "invisible": rellena la patente con el fondo que la rodea.

Dos métodos:
  - "ia":    LaMa (red de inpainting). Continúa líneas, brillos y texturas.
  - "suave": OpenCV a baja resolución + grano. Sin modelo, rápido, más liso.

El resultado de cada caja es un `Patch` en coordenadas de la foto completa, con
un alfa difuminado en el borde. Se calcula una vez (en segundo plano) y se pega
tanto en la vista previa (reducido) como al guardar: lo que ves es lo que se guarda.
"""

import os
import zlib
from dataclasses import dataclass

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image

from catedratico import sistema

LAMA_PATHS = [
    os.environ.get("CHAU_PATENTE_LAMA", ""),
    os.path.join(os.path.dirname(__file__), "..", "modelos", "lama.onnx"),
    "/usr/share/catedratico-3-puertas/lama.onnx",
]
LAMA_SIZE = 512
MASK_PAD = 0.12       # margen alrededor de la caja detectada (fracción del alto/ancho)
CONTEXT = 3.2         # lado del recorte de contexto = CONTEXT x lado mayor de la máscara


def lama_path():
    return next((p for p in LAMA_PATHS if p and os.path.exists(p)), None)


@dataclass
class Patch:
    x: int
    y: int
    rgba: Image.Image  # RGB + alfa difuminado

    def scaled(self, k):
        if k == 1:
            return self
        w, h = max(1, round(self.rgba.width * k)), max(1, round(self.rgba.height * k))
        return Patch(round(self.x * k), round(self.y * k), self.rgba.resize((w, h), Image.Resampling.LANCZOS))


def session_options(threads, spin):
    so = ort.SessionOptions()
    so.intra_op_num_threads = threads
    so.inter_op_num_threads = 1
    # Sin "spinning", los hilos de ORT duermen al esperar en vez de quemar CPU:
    # clave para que el modo en segundo plano no se note.
    so.add_session_config_entry("session.intra_op.allow_spinning", "1" if spin else "0")
    return so


class Lama:
    def __init__(self, threads=4, spin=True):
        path = lama_path()
        if not path:
            raise FileNotFoundError("No se encontró el modelo LaMa (lama.onnx)")
        with sistema.sin_avisos():
            self.session = ort.InferenceSession(path, session_options(threads, spin),
                                                providers=["CPUExecutionProvider"])

    def __call__(self, crop, mask):
        """crop: HxWx3 uint8, mask: HxW bool (True = rellenar). Devuelve HxWx3 uint8."""
        h, w = mask.shape
        img = cv2.resize(crop, (LAMA_SIZE, LAMA_SIZE), interpolation=cv2.INTER_AREA if max(h, w) > LAMA_SIZE else cv2.INTER_CUBIC)
        m = cv2.resize(mask.astype(np.uint8), (LAMA_SIZE, LAMA_SIZE), interpolation=cv2.INTER_NEAREST)
        x = img.astype(np.float32).transpose(2, 0, 1)[None] / 255.0
        mk = (m > 0).astype(np.float32)[None, None]
        out = self.session.run(None, {"image": x, "mask": mk})[0][0].transpose(1, 2, 0)
        out = np.clip(out, 0, 255).astype(np.uint8)
        return cv2.resize(out, (w, h), interpolation=cv2.INTER_CUBIC)


def classic_fill(crop, mask):
    """Rellena achicando hasta que el hueco mida ~12 px: el resultado es un degradé
    suave con los colores del borde, sin las "rayas" típicas de inpaint a tamaño real."""
    ys, xs = np.nonzero(mask)
    hole = max(1, min(np.ptp(ys) + 1, np.ptp(xs) + 1))
    k = float(np.clip(12 / hole, 0.04, 1.0))
    h, w = mask.shape
    sw, sh = max(8, round(w * k)), max(8, round(h * k))
    small = cv2.resize(crop, (sw, sh), interpolation=cv2.INTER_AREA)
    smask = cv2.resize(mask.astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_AREA)
    smask = cv2.dilate((smask > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
    filled = cv2.inpaint(small, smask, 3, cv2.INPAINT_TELEA)
    filled = cv2.GaussianBlur(filled, (3, 3), 0)
    return cv2.resize(filled, (w, h), interpolation=cv2.INTER_CUBIC)


def _match_grain(orig, filled, hole, ring, seed):
    """Agrega ruido al relleno para igualar el grano/ruido del sensor alrededor."""
    def hp_std(a, region):
        # Desvío robusto (MAD) del paso-alto en luminancia: los bordes reales del
        # anillo (contorno del paragolpes, etc.) no deben contar como "ruido".
        g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)
        hp = (g - cv2.GaussianBlur(g, (0, 0), 1.2))[region]
        return 1.4826 * float(np.median(np.abs(hp - np.median(hp)))) if hp.size else 0.0
    target = hp_std(orig, ring)
    have = hp_std(filled, hole)
    extra = np.sqrt(max(0.0, target ** 2 - have ** 2))
    if extra < 0.3:
        return filled
    rng = np.random.default_rng(seed)
    noise = rng.normal(0, extra, filled.shape[:2]).astype(np.float32)[..., None]
    return np.clip(filled.astype(np.float32) + noise, 0, 255).astype(np.uint8)


def make_patch(img, box, method, lama=None):
    """Calcula el parche de relleno de `box` sobre `img` (PIL RGB, foto completa)."""
    W, H = img.size
    bw, bh = box.x2 - box.x1, box.y2 - box.y1
    mx1 = max(0, int(box.x1 - bw * MASK_PAD - 2))
    my1 = max(0, int(box.y1 - bh * MASK_PAD - 2))
    mx2 = min(W, int(np.ceil(box.x2 + bw * MASK_PAD + 2)))
    my2 = min(H, int(np.ceil(box.y2 + bh * MASK_PAD + 2)))
    if mx2 - mx1 < 2 or my2 - my1 < 2:
        return None

    # Recorte cuadrado de contexto, centrado en el hueco y metido dentro de la foto.
    side = int(max(mx2 - mx1, my2 - my1) * CONTEXT)
    side = max(side, 96)
    side = min(side, W, H)
    cx, cy = (mx1 + mx2) / 2, (my1 + my2) / 2
    cx1 = int(np.clip(cx - side / 2, 0, W - side))
    cy1 = int(np.clip(cy - side / 2, 0, H - side))
    crop = np.asarray(img.crop((cx1, cy1, cx1 + side, cy1 + side)).convert("RGB")).copy()
    mask = np.zeros((side, side), bool)
    mask[my1 - cy1:my2 - cy1, mx1 - cx1:mx2 - cx1] = True

    filled = lama(crop, mask) if (method == "ia" and lama is not None) else classic_fill(crop, mask)

    # Grano parecido al del entorno (anillo de unos píxeles alrededor del hueco).
    grow = max(4, int(0.25 * min(mx2 - mx1, my2 - my1)))
    ring = cv2.dilate(mask.astype(np.uint8), np.ones((2 * grow + 1, 2 * grow + 1), np.uint8)).astype(bool) & ~mask
    seed = zlib.crc32(f"{box.x1:.1f},{box.y1:.1f},{box.x2:.1f},{box.y2:.1f}".encode())
    filled = _match_grain(crop, filled, mask, ring, seed)

    # Alfa: 1 dentro del hueco, rampa suave hacia afuera para que no se note el borde.
    feather = max(1.5, 0.08 * min(mx2 - mx1, my2 - my1))
    f = int(np.ceil(feather * 2))
    alpha = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((f + 1, f + 1), np.uint8))
    alpha = cv2.GaussianBlur(alpha, (0, 0), feather)
    alpha = np.maximum(alpha, mask.astype(np.uint8) * 255)

    # Guardar solo la zona que cambia (no todo el recorte de contexto).
    ys, xs = np.nonzero(alpha)
    y1, y2, x1, x2 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([filled[y1:y2, x1:x2], alpha[y1:y2, x1:x2]])
    return Patch(cx1 + int(x1), cy1 + int(y1), Image.fromarray(rgba, "RGBA"))


def paste(img, patches, k=1.0):
    out = img.convert("RGB").copy()
    for p in patches:
        if p is None:
            continue
        s = p.scaled(k)
        out.paste(s.rgba.convert("RGB"), (s.x, s.y), s.rgba.getchannel("A"))
    return out
