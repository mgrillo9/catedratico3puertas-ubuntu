"""Detección y difuminado de patentes. Sin dependencias de GUI."""

import os
import struct
from dataclasses import dataclass

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageFilter, ImageOps, UnidentifiedImageError

from catedratico import sistema
from catedratico.idioma import _

MODEL_PATHS = [
    os.environ.get("CHAU_PATENTE_MODELO", ""),
    os.path.join(os.path.dirname(__file__), "..", "modelos", "plates.onnx"),
    "/usr/share/catedratico-3-puertas/plates.onnx",
]

# Patentes chicas en fotos grandes: además de la imagen completa, se analizan
# recortes solapados para no perder las que quedan de pocos píxeles.
TILE_OVERLAP = 0.25

# Repaso de cerca: pedazos de este largo (fracción del lado mayor). Encuentra patentes que en la foto
# entera se escapan, pero también carteles y logos: cada hallazgo dudoso se vuelve a mirar con el auto
# alrededor (recortes de CONTEXTO veces su largo) y solo queda si el detector lo confirma.
PEDAZO = 0.3125
DUDOSA = 0.25
CONTEXTO = (18, 12, 8)
LARGO_MAX = 0.1                  # más grande que esto (del lado mayor), la foto entera ya la ve
FORMA = (0.5, 5.5)               # ancho / alto


@dataclass
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    score: float = 1.0

    def area(self):
        return max(0.0, self.x2 - self.x1) * max(0.0, self.y2 - self.y1)

    def iou(self, o):
        ix = max(0.0, min(self.x2, o.x2) - max(self.x1, o.x1))
        iy = max(0.0, min(self.y2, o.y2) - max(self.y1, o.y1))
        inter = ix * iy
        union = self.area() + o.area() - inter
        return inter / union if union else 0.0

    def dentro(self, o):
        """Qué parte de esta caja cae dentro de `o`."""
        ix = max(0.0, min(self.x2, o.x2) - max(self.x1, o.x1))
        iy = max(0.0, min(self.y2, o.y2) - max(self.y1, o.y1))
        return ix * iy / self.area() if self.area() else 0.0


class PlateDetector:
    def __init__(self, model_path=None, threads=0, spin=True):
        from .inpaint import session_options
        path = model_path or next(p for p in MODEL_PATHS if p and os.path.exists(p))
        with sistema.sin_avisos():
            self.session = ort.InferenceSession(path, session_options(threads, spin),
                                                providers=["CPUExecutionProvider"])
        inp = self.session.get_inputs()[0]
        self.input_name = inp.name
        self.size = inp.shape[2]

    def _run(self, img):
        """Letterbox a size x size, inferencia, y coordenadas de vuelta a `img`."""
        w, h = img.size
        r = self.size / max(w, h)
        nw, nh = round(w * r), round(h * r)
        canvas = Image.new("RGB", (self.size, self.size), (114, 114, 114))
        px, py = (self.size - nw) // 2, (self.size - nh) // 2
        canvas.paste(img.resize((nw, nh), Image.BILINEAR), (px, py))
        x = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
        out = self.session.run(None, {self.input_name: x})[0]
        boxes = []
        for _, x1, y1, x2, y2, _cls, score in out:
            boxes.append(Box((x1 - px) / r, (y1 - py) / r, (x2 - px) / r, (y2 - py) / r, float(score)))
        return boxes

    def detect(self, img, threshold=0.4):
        img = img.convert("RGB")
        w, h = img.size
        found = [(b, 0, 0) for b in self._run(img)]
        # Grilla de recortes del tamaño ~mitad de la imagen.
        tile = max(self.size, int(max(w, h) / 2))
        step = int(tile * (1 - TILE_OVERLAP))
        if max(w, h) > tile * 1.2:
            for ty in range(0, max(1, h - tile + step), step):
                for tx in range(0, max(1, w - tile + step), step):
                    crop = img.crop((tx, ty, min(w, tx + tile), min(h, ty + tile)))
                    found += [(b, tx, ty) for b in self._run(crop)]
        todas = [Box(b.x1 + ox, b.y1 + oy, b.x2 + ox, b.y2 + oy, b.score) for b, ox, oy in found]
        seguras = nms([b for b in todas if b.score >= threshold])
        dudosas = [b for b in todas if b.score < threshold] + self._de_cerca(img)
        for d in nms([b for b in dudosas if b.score >= DUDOSA and _posible(b, max(w, h))]):
            if all(d.dentro(s) < 0.9 for s in seguras):
                seguras += self._confirmar(img, d, threshold)
        return nms(seguras)

    def _de_cerca(self, img):
        lado = max(round(max(img.size) * PEDAZO), 200)
        xs, ys = (_cortes(largo, lado) for largo in img.size)
        return [Box(b.x1 + x, b.y1 + y, b.x2 + x, b.y2 + y, b.score) for x in xs for y in ys
                for b in self._run(img.crop((x, y, min(img.width, x + lado), min(img.height, y + lado))))]

    def _confirmar(self, img, d, threshold):
        """La caja que da el detector al mirar `d` con lo que la rodea, en una lista; vacía si no la ve."""
        cx, cy, largo = (d.x1 + d.x2) / 2, (d.y1 + d.y2) / 2, max(d.x2 - d.x1, d.y2 - d.y1)
        for veces in CONTEXTO:
            m = max(60, largo * veces) / 2
            x, y = max(0, int(cx - m)), max(0, int(cy - m))
            vistas = [Box(b.x1 + x, b.y1 + y, b.x2 + x, b.y2 + y, b.score)
                      for b in self._run(img.crop((x, y, min(img.width, int(cx + m)), min(img.height, int(cy + m)))))]
            vistas = [b for b in vistas if b.score >= threshold and b.iou(d) > 0.35]
            if vistas:
                return [max(vistas, key=lambda b: b.score)]
        return []


def _cortes(largo, lado):
    """Dónde empieza cada pedazo de `lado` para cubrir `largo`, solapados al menos un cuarto."""
    n = max(0, -(-(largo - lado) // max(1, lado * 3 // 4)))
    return [round((largo - lado) * i / n) for i in range(n + 1)] if n else [0]


def _posible(b, lado):
    ancho, alto = b.x2 - b.x1, b.y2 - b.y1
    return alto > 0 and max(ancho, alto) <= lado * LARGO_MAX and FORMA[0] <= ancho / alto <= FORMA[1]


def nms(boxes, iou_thr=0.3):
    """Una caja por patente. Si dos son la misma y una quedó cortada (por el borde de un recorte), se
    juntan: quedarse con la de más puntaje dejaba a veces media patente a la vista."""
    keep = []
    for b in sorted(boxes, key=lambda b: -b.score):
        for i, k in enumerate(keep):
            if b.iou(k) >= iou_thr or max(b.dentro(k), k.dentro(b)) >= 0.7 and b.area() < 4 * k.area():
                if max(b.dentro(k), k.dentro(b)) >= 0.7:
                    keep[i] = Box(min(b.x1, k.x1), min(b.y1, k.y1), max(b.x2, k.x2), max(b.y2, k.y2), k.score)
                break
        else:
            keep.append(b)
    return keep


def obscure_region(region: Image.Image, style: str) -> Image.Image:
    """Devuelve `region` irreconocible. `style`: 'blur', 'pixel' o 'solid'."""
    w, h = region.size
    if style == "pixel":
        small = region.resize((max(1, w // 12), max(1, h // 12)), Image.BILINEAR)
        return small.resize((w, h), Image.NEAREST)
    if style == "solid":
        return Image.new(region.mode, region.size, (20, 20, 20))
    # Desenfoque fuerte proporcional al alto de la patente: un radio fijo deja
    # legibles las patentes grandes (fotos de cerca) y sobra en las chicas.
    return region.filter(ImageFilter.GaussianBlur(radius=max(4, h / 3)))


def apply(img: Image.Image, boxes, style="blur", pad=0.15) -> Image.Image:
    out = img.convert("RGB").copy()
    W, H = out.size
    for b in boxes:
        pw, ph = (b.x2 - b.x1) * pad, (b.y2 - b.y1) * pad
        box = (int(max(0, b.x1 - pw)), int(max(0, b.y1 - ph)),
               int(min(W, b.x2 + pw)), int(min(H, b.y2 + ph)))
        if box[2] - box[0] < 2 or box[3] - box[1] < 2:
            continue
        out.paste(obscure_region(out.crop(box), style), box[:2])
    return out


HEIF_EXTS = (".heic", ".heif")  # fotos de iPhone y de varios Android


def load_heif(path):
    """HEIC/HEIF -> imagen PIL en RGB. PIL no los abre en Ubuntu: los decodifica GdkPixbuf
    (paquetes heif-gdk-pixbuf y libheif-plugin-libde265). libheif ya aplica la rotación que
    trae el archivo, así que la foto sale derecha."""
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error as ex:
        raise OSError(_("No se pudo leer el HEIC ({motivo}). ¿Están instalados heif-gdk-pixbuf y "
                        "libheif-plugin-libde265?", motivo=ex.message)) from None
    mode = "RGBA" if pb.get_has_alpha() else "RGB"
    im = Image.frombuffer(mode, (pb.get_width(), pb.get_height()), pb.get_pixels(), "raw", mode,
                          pb.get_rowstride(), 1)
    return im.convert("RGB")  # copia: los píxeles originales son del pixbuf


def _boxes(buf, a, b):
    """Cajas ISO-BMFF entre buf[a:b]: (tipo, inicio del contenido, fin)."""
    pos = a
    while pos + 8 <= b:
        size, typ = struct.unpack(">I4s", buf[pos:pos + 8])
        hdr = 8
        if size == 1 and pos + 16 <= b:
            size, hdr = struct.unpack(">Q", buf[pos + 8:pos + 16])[0], 16
        elif size == 0:
            size = b - pos
        if size < hdr or pos + size > b:
            return
        yield typ, pos + hdr, pos + size
        pos += size


def _exif_item(buf, a, b):
    """Número de ítem del EXIF dentro de la caja iinf (o None)."""
    p = a + 4 + (2 if buf[a] == 0 else 4)
    for typ, x, y in _boxes(buf, p, b):
        if typ != b"infe":
            continue
        if buf[x] == 2:
            iid, kind = struct.unpack(">H", buf[x + 4:x + 6])[0], buf[x + 8:x + 12]
        elif buf[x] == 3:
            iid, kind = struct.unpack(">I", buf[x + 4:x + 8])[0], buf[x + 10:x + 14]
        else:
            continue
        if kind == b"Exif":
            return iid
    return None


def _item_extents(buf, a, want):
    """(método de construcción, base, [(desplazamiento, largo)]) del ítem `want` según iloc."""
    ver, p = buf[a], a + 4
    osz, lsz, bsz = buf[p] >> 4, buf[p] & 15, buf[p + 1] >> 4
    isz = buf[p + 1] & 15 if ver in (1, 2) else 0
    p += 2

    def num(n):
        nonlocal p
        v = int.from_bytes(buf[p:p + n], "big")
        p += n
        return v

    count = num(2 if ver < 2 else 4)
    for _ in range(count):
        iid = num(2 if ver < 2 else 4)
        method = num(2) & 15 if ver in (1, 2) else 0
        num(2)  # data_reference_index
        base = num(bsz)
        ext = []
        for _ in range(num(2)):
            if isz:
                num(isz)
            ext.append((num(osz), num(lsz)))
        if iid == want:
            return method, base, ext
    return None


def heif_exif(path):
    """Los datos EXIF guardados dentro de un HEIC/HEIF como PIL.Image.Exif, o None si no trae.
    PIL no abre HEIC, así que se leen directo del contenedor: meta > iinf (cuál ítem es el
    «Exif») y meta > iloc (dónde está ese ítem en el archivo)."""
    with open(path, "rb") as f:
        size = f.seek(0, 2)
        pos = 0
        while pos + 16 <= size:
            f.seek(pos)
            head = f.read(16)
            n, typ = struct.unpack(">I4s", head[:8])
            hdr = 8
            if n == 1:
                n, hdr = struct.unpack(">Q", head[8:16])[0], 16
            elif n == 0:
                n = size - pos
            if n < hdr:
                return None
            if typ == b"meta":
                f.seek(pos + hdr + 4)  # después de versión y banderas
                meta = f.read(min(n - hdr - 4, 8_000_000))
                break
            pos += n
        else:
            return None
        item = loc = None
        for typ, a, b in _boxes(meta, 0, len(meta)):
            if typ == b"iinf":
                item = _exif_item(meta, a, b)
            elif typ == b"iloc":
                loc = a
        found = _item_extents(meta, loc, item) if item is not None and loc is not None else None
        if not found or found[0] != 0:  # solo ítems con desplazamientos dentro del archivo
            return None
        data = b""
        for off, ln in found[2]:
            f.seek(found[1] + off)
            data += f.read(ln)
    tiff = data[4 + int.from_bytes(data[:4], "big"):]  # los 4 primeros bytes dicen dónde empieza el TIFF
    if tiff[:2] not in (b"II", b"MM"):
        return None
    ex = Image.Exif()
    ex.load(b"Exif\x00\x00" + tiff)
    return ex


def load_image(path):
    if path.lower().endswith(HEIF_EXTS):
        return load_heif(path)
    try:
        # Respeta la orientación EXIF de las fotos verticales del celular.
        return ImageOps.exif_transpose(Image.open(path))
    except UnidentifiedImageError as first:
        try:
            return load_heif(path)  # p. ej. un HEIC guardado con extensión .jpg
        except Exception:
            raise first from None


def _heif_preview(path, max_size):
    im = load_heif(path)
    full = im.size
    im.thumbnail((max_size, max_size))
    return im, full


def load_preview(path, max_size):
    """Versión reducida para pantalla y el tamaño (ancho, alto) de la foto completa."""
    if path.lower().endswith(HEIF_EXTS):
        return _heif_preview(path, max_size)
    try:
        im = Image.open(path)
    except UnidentifiedImageError as first:
        try:
            return _heif_preview(path, max_size)
        except Exception:
            raise first from None
    w, h = im.size
    if im.getexif().get(0x0112, 1) in (5, 6, 7, 8):  # orientaciones que giran 90°
        w, h = h, w
    im.draft("RGB", (max_size, max_size))  # JPEG decodifica directo a menor tamaño
    im = ImageOps.exif_transpose(im).convert("RGB")
    im.thumbnail((max_size, max_size))
    return im, (w, h)
