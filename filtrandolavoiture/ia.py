"""Reconocimiento de fotos de autos con CLIP (ViT-B/32) en la CPU, sin internet.

CLIP convierte la foto en un vector y lo compara con vectores de frases precalculados
(modelos/textos.npz, ver herramientas/textos.py). La probabilidad de "auto" es la suma
de las probabilidades de las frases de autos."""

import os
import warnings

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

from catedratico import sistema
from catedratico.idioma import _

# Son fotos propias: dejar pasar panorámicas enormes (el JPEG igual se decodifica a 1/8).
Image.MAX_IMAGE_PIXELS = 600_000_000
# «AVIF support not installed» y parecidos: esos formatos los abre GdkPixbuf.
warnings.filterwarnings("ignore", category=UserWarning, module=r"PIL\.")


VISION = "clip-vision.onnx"
TEXTS = "textos.npz"
SIZE = 224
MEAN = np.array([0.48145466, 0.4578275, 0.40821073], dtype=np.float32)
STD = np.array([0.26862954, 0.26130258, 0.27577711], dtype=np.float32)
LOGIT_SCALE = 100.0  # el de CLIP entrenado (exp(4.6052))
THUMB = (176, 132)

ort.set_default_logger_severity(3)  # sin avisos de onnxruntime en la terminal


def model_dir():
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.environ.get("CATEDRATICO_MODELOS"), "/usr/share/catedratico-3-puertas",
              os.path.join(here, "..", "modelos")):
        if d and os.path.isfile(os.path.join(d, VISION)):
            return os.path.normpath(d)
    raise FileNotFoundError(_("No se encontró el modelo {archivo}", archivo=VISION))


def _flatten(im):
    """A RGB, poniendo lo transparente sobre blanco (capturas, logos)."""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (255, 255, 255))
        bg.paste(im, mask=im.getchannel("A"))
        return bg
    return im.convert("RGB")


def _load_pixbuf(path, side):
    """Para lo que PIL no abre (HEIC del iPhone, JPEG XL, algunos RAW): GdkPixbuf con
    los cargadores del sistema."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf
    pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, side * 2, side * 2, True)
    pb = pb.apply_embedded_orientation() or pb
    n = pb.get_n_channels()
    data = pb.get_pixels()
    im = Image.frombuffer("RGBA" if n == 4 else "RGB", (pb.get_width(), pb.get_height()), data,
                          "raw", "RGBA" if n == 4 else "RGB", pb.get_rowstride(), 1)
    return _flatten(im.copy())


def load_small(path, side=SIZE):
    """La foto ya orientada, con el lado corto >= `side` (o la original si es más chica).
    En JPEG decodifica directo a 1/2, 1/4 u 1/8: una foto de 24 MP tarda ~15 ms en vez de ~250."""
    try:
        with Image.open(path) as im:
            if im.format == "JPEG":
                im.draft("RGB", (side, side))
            if getattr(im, "n_frames", 1) > 1:
                im.seek(0)
            im.load()
            im = ImageOps.exif_transpose(im)
            return _flatten(im)
    except Exception as first:
        try:
            return _load_pixbuf(path, side)
        except Exception:
            raise first from None


def thumbnail(img):
    t = ImageOps.contain(img, THUMB, Image.Resampling.BILINEAR)
    return t.tobytes(), t.width, t.height


def to_input(img):
    """Como el preprocesado de CLIP: lado corto a 224 (bicúbico) y recorte central."""
    w, h = img.size
    r = SIZE / min(w, h)
    nw, nh = max(SIZE, round(w * r)), max(SIZE, round(h * r))
    img = img.resize((nw, nh), Image.Resampling.BICUBIC, reducing_gap=2.0)
    x, y = (nw - SIZE) // 2, (nh - SIZE) // 2
    a = np.asarray(img.crop((x, y, x + SIZE, y + SIZE)), dtype=np.float32) / 255.0
    return ((a - MEAN) / STD).transpose(2, 0, 1)


class Classifier:
    """Una sesión de onnxruntime. Es segura para usar desde varios hilos a la vez,
    pero cada hilo de trabajo usa la suya para no pisarse los hilos internos."""

    def __init__(self, threads=1, spin=False):
        d = model_dir()
        so = ort.SessionOptions()
        so.intra_op_num_threads = threads
        so.inter_op_num_threads = 1
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        so.add_session_config_entry("session.intra_op.allow_spinning", "1" if spin else "0")
        with sistema.sin_avisos():
            self.sess = ort.InferenceSession(os.path.join(d, VISION), so, providers=["CPUExecutionProvider"])
        t = np.load(os.path.join(d, TEXTS))
        self.texts = t["emb"].astype(np.float32)
        self.is_car = t["is_car"].astype(bool)
        self.phrases = [str(p) for p in t["phrases"]]

    def embed(self, batch):
        e = self.sess.run(None, {"pixel_values": np.ascontiguousarray(batch, dtype=np.float32)})[0]
        return e / np.linalg.norm(e, axis=1, keepdims=True)

    def car_probability(self, emb):
        """emb: (n, 512) normalizados -> (prob. de auto (n,), índice de la frase ganadora (n,))."""
        logits = LOGIT_SCALE * emb @ self.texts.T
        logits -= logits.max(axis=1, keepdims=True)
        p = np.exp(logits)
        p /= p.sum(axis=1, keepdims=True)
        return p[:, self.is_car].sum(axis=1), p.argmax(axis=1)

    def classify(self, img):
        prob, best = self.car_probability(self.embed(to_input(img)[None]))
        return float(prob[0]), self.phrases[int(best[0])]
