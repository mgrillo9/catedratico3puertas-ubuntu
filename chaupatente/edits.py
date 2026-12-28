"""Edición: girar, enderezar (manual o automático), recortar/rellenar a una
proporción, filtros de luz y escalado de exportación. Sin GUI."""

import math
from dataclasses import dataclass, replace

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageOps

from catedratico.idioma import N_

# Las claves de estas tablas van a los ajustes guardados y a las opciones de la terminal: no
# cambian con el idioma (N_ solo las marca para traducirlas al mostrarlas).

# Relaciones de aspecto ancho/alto. "Original" se resuelve con la foto ya girada.
ASPECTS = {
    N_("Libre"): None,
    N_("Original"): "orig",
    "1:1": 1.0,
    "4:5 (Instagram)": 4 / 5,
    "3:2": 3 / 2,
    "4:3": 4 / 3,
    "16:9": 16 / 9,
    N_("9:16 (historias)"): 9 / 16,
}

# Qué hacer cuando la foto no tiene la proporción elegida.
FITS = {
    "recortar": N_("Recortar"),
    "difuminado": N_("Rellenar con fondo difuminado"),
    "negro": N_("Rellenar con negro"),
    "blanco": N_("Rellenar con blanco"),
}

# clave: (etiqueta, mínimo, máximo)
LIGHT = {
    "exposure": (N_("Exposición"), -100, 100),
    "contrast": (N_("Contraste"), -100, 100),
    "highlights": (N_("Luces"), -100, 100),
    "shadows": (N_("Sombras"), -100, 100),
    "fade": (N_("Desvanecer"), 0, 100),
    "saturation": (N_("Saturación"), -100, 100),
    "vibrance": (N_("Intensidad"), -100, 100),
    "warmth": (N_("Temperatura"), -100, 100),
    "tint": (N_("Matiz"), -100, 100),
    "clarity": (N_("Claridad"), -100, 100),
    "sharpness": (N_("Nitidez"), 0, 100),
    "vignette": (N_("Viñeta"), -100, 100),
}
LIGHT_KEYS = tuple(LIGHT)

PRESETS = {
    N_("Original"): {},
    N_("Vívido"): {"contrast": 20, "vibrance": 35, "shadows": 10, "clarity": 15},
    N_("Spotter"): {"contrast": 25, "highlights": -30, "shadows": 25, "vibrance": 25, "clarity": 30,
                "sharpness": 30, "vignette": -20},
    N_("Contraluz"): {"exposure": 10, "shadows": 60, "highlights": -40},
    N_("Nublado"): {"exposure": 12, "warmth": 20, "vibrance": 30, "contrast": 10},
    N_("Atardecer"): {"warmth": 45, "tint": 10, "highlights": -20, "vibrance": 20, "vignette": -25},
    N_("Película"): {"fade": 35, "contrast": -10, "warmth": 15, "saturation": -15, "vignette": -15},
    N_("Dramático"): {"contrast": 45, "highlights": -40, "shadows": -10, "saturation": -20,
                  "clarity": 45, "vignette": -35},
    N_("Frío"): {"warmth": -30, "tint": -5},
    N_("B/N"): {"saturation": -100, "contrast": 25, "clarity": 20},
}


@dataclass
class Edits:
    rot: int = 0              # giro en pasos de 90°, antihorario (0, 90, 180, 270)
    flip: bool = False        # espejo horizontal
    straighten: float = 0.0   # grados finos, -10..10
    crop: tuple | None = None  # (x1, y1, x2, y2) en fracciones 0..1 de la foto girada
    aspect: str = "Libre"
    fit: str = "recortar"
    exposure: int = 0
    contrast: int = 0
    highlights: int = 0
    shadows: int = 0
    fade: int = 0
    saturation: int = 0
    vibrance: int = 0
    warmth: int = 0
    tint: int = 0
    clarity: int = 0
    sharpness: int = 0
    vignette: int = 0

    def light(self):
        return {k: getattr(self, k) for k in LIGHT_KEYS}

    def copy(self):
        return replace(self)


def with_light(e: Edits, values: dict):
    out = e.copy()
    for k in LIGHT_KEYS:
        setattr(out, k, int(values.get(k, 0)))
    return out


# --- geometría ------------------------------------------------------------------

_TRANSPOSE = {90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180,
              270: Image.Transpose.ROTATE_270}


def max_inscribed(w, h, angle):
    """Mayor rectángulo alineado a los ejes dentro de un w x h girado `angle` rad."""
    if w <= 0 or h <= 0:
        return 0, 0
    long_w = w >= h
    side_long, side_short = (w, h) if long_w else (h, w)
    s, c = abs(math.sin(angle)), abs(math.cos(angle))
    if side_short <= 2 * s * c * side_long or abs(s - c) < 1e-10:
        x = 0.5 * side_short
        return (x / s, x / c) if long_w else (x / c, x / s)
    cos2 = c * c - s * s
    return (w * c - h * s) / cos2, (h * c - w * s) / cos2


def orient(img, e: Edits):
    """Giro de 90°, espejo y enderezado (sin recorte de proporción)."""
    if e.rot % 360:
        img = img.transpose(_TRANSPOSE[e.rot % 360])
    if e.flip:
        img = ImageOps.mirror(img)
    if e.straighten:
        w, h = img.size
        rot = img.rotate(-e.straighten, resample=Image.Resampling.BICUBIC, expand=True)
        # Recorta las esquinas vacías que deja el giro fino.
        iw, ih = max_inscribed(w, h, math.radians(e.straighten))
        cx, cy = rot.width / 2, rot.height / 2
        img = rot.crop((round(cx - iw / 2), round(cy - ih / 2), round(cx + iw / 2), round(cy + ih / 2)))
    return img


def aspect_value(name, size):
    v = ASPECTS.get(name)
    if v == "orig":
        return size[0] / size[1]
    return v


def centered_crop(ratio, size):
    """Mayor recorte centrado con relación `ratio` (ancho/alto en píxeles), en fracciones."""
    W, H = size
    if ratio is None:
        return None
    if W / H > ratio:
        fw = (H * ratio) / W
        return ((1 - fw) / 2, 0.0, (1 + fw) / 2, 1.0)
    fh = (W / ratio) / H
    return (0.0, (1 - fh) / 2, 1.0, (1 + fh) / 2)


def crop_box(e: Edits, size):
    """Recorte efectivo en fracciones: el manual, o el centrado si se recorta a una proporción."""
    if e.crop:
        return e.crop
    if e.fit == "recortar":
        return centered_crop(aspect_value(e.aspect, size), size)
    return None


def pad_to(img, ratio, mode):
    """Agranda el lienzo hasta `ratio` sin cortar nada de la foto."""
    W, H = img.size
    if ratio is None or abs(W / H - ratio) < 1e-3:
        return img
    CW, CH = (W, round(W / ratio)) if W / H > ratio else (round(H * ratio), H)
    if mode == "difuminado":
        # Fondo: la misma foto ampliada para cubrir, muy desenfocada y algo más oscura.
        small = ImageOps.fit(img.convert("RGB"), (max(8, CW // 10), max(8, CH // 10)))
        small = small.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * 0.8))
        canvas = small.resize((CW, CH), Image.Resampling.BICUBIC)
    else:
        canvas = Image.new("RGB", (CW, CH), (0, 0, 0) if mode == "negro" else (255, 255, 255))
    canvas.paste(img.convert("RGB"), ((CW - W) // 2, (CH - H) // 2))
    return canvas


def frame(img, e: Edits):
    """Recorte manual / a proporción, o relleno hasta la proporción."""
    box = crop_box(e, img.size)
    if box:
        W, H = img.size
        x1, y1, x2, y2 = box
        img = img.crop((round(x1 * W), round(y1 * H), round(x2 * W), round(y2 * H)))
    if e.fit != "recortar":
        img = pad_to(img, aspect_value(e.aspect, img.size), e.fit)
    return img


def geometry(img, e: Edits):
    return frame(orient(img, e), e)


def _refine_angle(edges, x1, y1, x2, y2, band=2.0):
    """Ángulo real (grados, en (-90, 90]) de un segmento de Hough.

    Hough tiene un sesgo hacia 0° y 90° exactos: una recta inclinada 1-2° sobre
    píxeles enteros es una "escalera" que cae en la celda de 0°. Se reajusta una
    recta a los píxeles de borde que están a menos de `band` px del segmento."""
    H, W = edges.shape
    bx1, bx2 = max(0, min(x1, x2) - 3), min(W, max(x1, x2) + 4)
    by1, by2 = max(0, min(y1, y2) - 3), min(H, max(y1, y2) + 4)
    ys, xs = np.nonzero(edges[by1:by2, bx1:bx2])
    if len(xs) < 10:
        return None
    xs, ys = xs + bx1, ys + by1
    dx, dy = float(x2 - x1), float(y2 - y1)
    n = math.hypot(dx, dy)
    dist = np.abs((xs - x1) * dy - (ys - y1) * dx) / n
    sel = dist <= band
    if sel.sum() < 10:
        return None
    pts = np.column_stack([xs[sel], ys[sel]]).astype(np.float32)
    vx, vy = cv2.fitLine(pts, cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()[:2]
    a = math.degrees(math.atan2(vy, vx))
    return a + 180 if a <= -90 else a - 180 if a > 90 else a


def detect_tilt(img, max_angle=8.0):
    """Corrección de enderezado sugerida (grados, mismo signo que Edits.straighten),
    o 0.0 si no hay líneas suficientes para decidir con confianza.

    Manda lo vertical (postes, columnas, aristas de edificios, puertas): en fotos de
    autos las líneas horizontales casi siempre están en perspectiva y engañan.
    Solo si no hay verticales se usan horizontales muy cercanas a 0°."""
    small = img.convert("L")
    small.thumbnail((1200, 1200))
    g = cv2.GaussianBlur(np.asarray(small), (3, 3), 0)
    edges = cv2.Canny(g, 60, 160)
    H, W = g.shape
    L = min(H, W)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 1440, threshold=60,
                            minLineLength=int(L * 0.10), maxLineGap=6)
    if lines is None:
        return 0.0
    margin = 0.015 * max(H, W)
    vert, horiz = [], []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):  # OpenCV 4: (N,1,4); OpenCV 5: (N,4)
        if max(x1, x2) < margin or min(x1, x2) > W - margin or \
           max(y1, y2) < margin or min(y1, y2) > H - margin:
            continue  # bordes de la foto, no del mundo
        a = _refine_angle(edges, x1, y1, x2, y2)
        if a is None:
            continue
        length = math.hypot(x2 - x1, y2 - y1)
        if abs(abs(a) - 90) <= max_angle:
            vert.append((a - 90 if a > 0 else a + 90, length))
        elif abs(a) <= 3:
            horiz.append((a, length))
    use = vert if sum(w for _, w in vert) >= L * 0.4 else horiz
    if len(use) < 2 or sum(w for _, w in use) < L * 0.4:
        return 0.0
    devs = np.array([d for d, _ in use])
    weights = np.array([w for _, w in use])
    order = np.argsort(devs)
    cum = np.cumsum(weights[order])
    tilt = float(devs[order][np.searchsorted(cum, cum[-1] / 2)])  # mediana ponderada
    return 0.0 if abs(tilt) < 0.2 else round(-tilt, 1)


# --- luz y filtros ----------------------------------------------------------------

def _tone_lut(e: Edits):
    x = np.arange(256, dtype=np.float32) / 255
    y = np.minimum(1.0, x * 2 ** (e.exposure / 100))     # ±1 paso de exposición
    # Curvas que valen 0 en los extremos: sombras pesan en ~1/3, luces en ~2/3.
    y = y + e.shadows / 100 * 1.2 * y * (1 - y) ** 2
    y = y + e.highlights / 100 * 1.2 * y * y * (1 - y)
    y = (y - 0.5) * (1 + e.contrast / 200) + 0.5
    f = e.fade / 100 * 0.18                              # negros "lavados"
    y = f + y * (1 - f)
    return np.clip(y, 0, 1)


def _big_blur(a, sigma):
    """Desenfoque de radio grande calculado en chico: lo que sobrevive a un sigma
    grande es baja frecuencia, así que reducir antes no cambia el resultado."""
    f = max(1, int(sigma / 4))
    if f == 1:
        return cv2.GaussianBlur(a, (0, 0), sigma)
    h, w = a.shape[:2]
    small = cv2.resize(a, (max(1, w // f), max(1, h // f)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(small, (0, 0), sigma / f), (w, h), interpolation=cv2.INTER_LINEAR)


def light(img, e: Edits):
    vals = e.light()
    if not any(vals.values()):
        return img
    a = np.ascontiguousarray(np.asarray(img.convert("RGB")))
    # Tono + balance de blancos: una tabla de 256 valores por canal.
    base = _tone_lut(e)
    t, m = e.warmth / 100, e.tint / 100
    gains = (1 + 0.18 * t + 0.06 * m, 1 + 0.04 * t - 0.12 * m, 1 - 0.18 * t + 0.06 * m)  # R, G, B
    lut = np.stack([np.clip(base * g, 0, 1) for g in gains], axis=1) * 255
    a = cv2.LUT(a, np.round(lut).astype(np.uint8).reshape(1, 256, 3))

    if e.vibrance:
        # Intensidad: sube más lo poco saturado que lo ya saturado (tabla sobre S de HSV).
        hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
        s = np.arange(256, dtype=np.float32) / 255
        slut = np.clip(s * (1 + e.vibrance / 100 * (1 - s)) * 255, 0, 255).astype(np.uint8)
        hsv[..., 1] = cv2.LUT(hsv[..., 1], slut)
        a = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    if e.saturation:
        # Mezcla con la luminancia: en B/N un auto rojo queda gris medio, no blanco.
        gray = cv2.cvtColor(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2RGB)
        k = 1 + e.saturation / 100
        a = cv2.addWeighted(a, k, gray, 1 - k, 0)

    long_side = max(a.shape[:2])
    if e.clarity > 0:  # contraste local con radio grande, proporcional al tamaño
        p = e.clarity / 100 * 0.6
        a = cv2.addWeighted(a, 1 + p, _big_blur(a, long_side / 160), -p, 0)
    elif e.clarity < 0:
        q = -e.clarity / 200
        a = cv2.addWeighted(a, 1 - q, _big_blur(a, long_side / 500), q, 0)
    if e.sharpness:
        p = e.sharpness / 100 * 1.2
        a = cv2.addWeighted(a, 1 + p, cv2.GaussianBlur(a, (0, 0), max(0.7, long_side / 2400)), -p, 0)
    if e.vignette:
        h, w = a.shape[:2]
        sh, sw = max(2, h // 8), max(2, w // 8)
        yy, xx = np.ogrid[-1:1:complex(sh), -1:1:complex(sw)]
        r = np.sqrt(xx * xx + yy * yy) / math.sqrt(2)
        ramp = np.clip((r - 0.35) / 0.65, 0, 1) ** 2
        k = cv2.resize((1 + e.vignette / 100 * 0.7 * ramp).astype(np.float32), (w, h))
        a = cv2.multiply(a, cv2.merge([k, k, k]), dtype=cv2.CV_8U)
    return Image.fromarray(a)


def auto_light(img):
    """Ajuste automático a partir del histograma de luminancia."""
    g = img.convert("L")
    g.thumbnail((800, 800))
    a = np.asarray(g, dtype=np.float32) / 255
    p2, p50, p98 = np.percentile(a, [2, 50, 98])
    vals = {}
    vals["exposure"] = int(np.clip(math.log2(0.46 / max(p50, 0.02)) * 100 * 0.6, -60, 60))
    spread = max(p98 - p2, 0.05)
    vals["contrast"] = int(np.clip((0.85 - spread) * 80, -20, 35))
    if p98 > 0.97:
        vals["highlights"] = -30
    if p2 < 0.04:
        vals["shadows"] = 25
    vals["vibrance"] = 15
    return vals


def render(img, e: Edits):
    """Geometría + luz. La imagen que entra ya debe tener las patentes tapadas."""
    return light(geometry(img, e), e)


# --- exportación --------------------------------------------------------------------

SIZES = {
    "Original": None,
    N_("1080 px (lado largo)"): 1080,
    "1440 px": 1440,
    "2048 px": 2048,
    "2560 px": 2560,
    "3840 px (4K)": 3840,
    "75 %": 0.75,
    "50 %": 0.5,
    N_("Personalizado"): "custom",
}
FORMATS = {"JPEG": ".jpg", "WebP": ".webp", "PNG": ".png"}


@dataclass
class Export:
    size: str = "Original"
    custom: int = 1600       # lado largo, si size == "Personalizado"
    upscale: bool = False    # permitir agrandar fotos más chicas que el tamaño elegido
    fmt: str = "JPEG"
    quality: int = 92
    keep_exif: bool = False  # datos de cámara (nunca GPS)
    out_dir: str | None = None  # None = subcarpeta «tapadas» junto a cada foto
    auto_straighten: bool = False  # al procesar carpetas
    overwrite: bool = False  # reemplazar la foto original (que va a la papelera) en vez de hacer una copia


def scale(img, ex: Export):
    v = SIZES.get(ex.size)
    if v is None:
        return img
    w, h = img.size
    if v == "custom":
        v = ex.custom
    k = v if isinstance(v, float) else v / max(w, h)
    if k >= 1 and not ex.upscale:
        return img
    size = (max(1, round(w * k)), max(1, round(h * k)))
    out = img.resize(size, Image.Resampling.LANCZOS, reducing_gap=3.0)
    if k > 1.3:  # al agrandar, recuperar un poco de definición
        out = out.filter(ImageFilter.UnsharpMask(radius=1.0 * k, percent=60, threshold=2))
    return out
