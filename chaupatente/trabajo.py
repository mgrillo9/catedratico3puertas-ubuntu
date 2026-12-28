"""Trabajo en segundo plano: perfiles de rendimiento, hilos con sus propios
modelos, y el procesamiento de cada foto (detectar, rellenar, guardar). Sin GUI."""

import functools
import itertools
import json
import os
import queue
import shutil
import threading
import time
from dataclasses import asdict, dataclass, field, fields, replace

import cv2
from PIL import Image, ImageOps

from catedratico import equipo, sistema
from catedratico.idioma import N_

from . import core, inpaint
from . import edits as ed

EXTS = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif")
OUT_DIRNAME = "tapadas"
METHODS = {
    "ia": N_("Relleno IA (invisible)"),
    "suave": N_("Relleno suave"),
    "blur": N_("Desenfoque"),
    "pixel": N_("Pixelado"),
    "solid": N_("Rectángulo negro"),
}
FILL = ("ia", "suave")

# Cada perfil: cuántas fotos a la vez (workers), hilos por foto para la IA, prioridad de CPU
# (nice 0..19), disco en modo "solo si está libre", si los hilos de onnxruntime esperan
# girando y una pausa entre fotos. Se calculan para esta compu: ver equipo.perfiles_relleno.
PROFILES = equipo.perfiles_relleno(equipo.actual())
N_("Máximo esfuerzo"), N_("Normal"), N_("Leve")

# Tras este rato sin fotos, cada hilo suelta sus modelos (~1 GB): con la suite en una sola
# ventana, el programa puede quedar abierto de fondo mientras se usa otro.
SOLTAR_MODELOS = 60.0


@dataclass
class Settings:
    method: str = "ia"
    profile: str = "Normal"
    export: ed.Export = field(default_factory=ed.Export)
    defaults: ed.Edits = field(default_factory=ed.Edits)  # luz/proporción para fotos nuevas

    CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    PATH = os.path.join(CONFIG, "chau-patente", "ajustes.json")
    OLD_PATH = os.path.join(CONFIG, "tapa-patentes", "ajustes.json")  # antes se llamaba Tapa Patentes

    @classmethod
    def _read(cls):
        """Los ajustes guardados; si todavía no hay, los del nombre anterior de la app."""
        for path in (cls.PATH, cls.OLD_PATH):
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                continue
        return None

    @classmethod
    def load(cls):
        s = cls()
        d = cls._read()
        if d is None:
            return s
        s.method = d.get("method", s.method) if d.get("method") in METHODS else s.method
        s.profile = d.get("profile", s.profile) if d.get("profile") in PROFILES else s.profile
        for obj, key in ((s.export, "export"), (s.defaults, "defaults")):
            names = {f.name for f in fields(obj)}
            for k, v in d.get(key, {}).items():
                if k in names and k != "crop":
                    setattr(obj, k, v)
        return s

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.PATH), exist_ok=True)
            d = {"method": self.method, "profile": self.profile,
                 "export": asdict(self.export), "defaults": asdict(self.defaults)}
            d["defaults"].pop("crop", None)
            with open(self.PATH, "w", encoding="utf-8") as f:
                json.dump(d, f, indent=1)
        except OSError:
            pass


class Photo:
    def __init__(self, path, edits, root=None):
        self.path = path
        self.root = root          # carpeta procesada (para replicar subcarpetas en la salida)
        self.edits = edits
        self.boxes = None         # None = todavía no se detectó
        self.patches = {}         # clave de caja -> inpaint.Patch
        self.size = None
        self.detected = False
        self.queued = self.urgent = self.patching = False
        self.detecting = False    # un hilo la está analizando (ver process)
        self.auto_save = False
        self.saved = False
        self.replaced = False     # el archivo original ya es la versión tapada
        self.lock = threading.Lock()   # un trabajo por vez sobre la misma foto
        self.error = None
        self.thumb = None


def patch_key(method, b):
    return (method, round(b.x1), round(b.y1), round(b.x2), round(b.y2))


def find_images(paths, recursive=False):
    out = []
    for p in paths:
        if os.path.isdir(p):
            if recursive:
                for root, dirs, files in os.walk(p):
                    # No volver a procesar las salidas ni carpetas ocultas.
                    dirs[:] = sorted(d for d in dirs if d != OUT_DIRNAME and not sistema.saltear_carpeta(root, d))
                    out += [os.path.join(root, f) for f in sorted(files) if f.lower().endswith(EXTS)]
            else:
                out += sorted(os.path.join(p, f) for f in os.listdir(p) if f.lower().endswith(EXTS))
        elif p.lower().endswith(EXTS):
            out.append(p)
    return out


@functools.lru_cache(maxsize=32)
def _same_name(folder, _mtime):
    """Nombre sin extensión (sin distinguir mayúsculas) -> cuántas fotos de la carpeta lo comparten.
    La fecha de la carpeta va en la clave: si se suma o se borra una foto, se vuelve a mirar."""
    count = {}
    try:
        for f in os.listdir(folder):
            if f.lower().endswith(EXTS):
                key = os.path.splitext(f)[0].casefold()
                count[key] = count.get(key, 0) + 1
    except OSError:
        pass
    return count


def output_path(ph, ex: ed.Export):
    """Dónde se guarda la foto tapada. Si en la carpeta hay otra foto con el mismo nombre y otra
    extensión (IMG_1234.HEIC e IMG_1234.JPG, como deja el iPhone), cada una lleva la suya en el
    nombre, «IMG_1234 (HEIC).jpg», salvo la que ya tiene la del formato de salida (.JPG o .jpg
    para JPEG): así no se pisan. Si igual coinciden dos, destination() le pone «(2)» a la segunda."""
    base, ext = os.path.splitext(os.path.basename(ph.path))
    out_ext = ed.FORMATS[ex.fmt]
    if ext.lower() != out_ext:
        folder = os.path.dirname(os.path.abspath(ph.path))
        try:
            mtime = os.stat(folder).st_mtime_ns
        except OSError:
            mtime = 0
        if _same_name(folder, mtime).get(base.casefold(), 0) > 1:
            base += f" ({ext[1:].upper()})"
    if ex.out_dir:
        sub = os.path.relpath(os.path.dirname(ph.path), ph.root) if ph.root else ""
        folder = os.path.normpath(os.path.join(ex.out_dir, sub))
    else:
        folder = os.path.join(os.path.dirname(ph.path), OUT_DIRNAME)
    return os.path.join(folder, base + out_ext)


_taken = {}                 # destino (normalizado) -> foto que lo usa, en esta sesión
_taken_lock = threading.Lock()


def destination(ph, ex: ed.Export, reserve=True):
    """output_path, sin pisar lo que guardó otra foto en esta misma sesión: dos fotos de carpetas
    distintas que van a la misma carpeta de salida (una elegida a mano, o --salida) salen
    «IMG_1234.jpg» e «IMG_1234 (2).jpg». Volver a guardar la misma foto usa el mismo nombre.
    Una copia tampoco pisa su propio original, aunque se elija como salida la carpeta donde está.
    Con reserve=False solo dice qué nombre le tocaría."""
    dest = output_path(ph, ex)
    stem, ext = os.path.splitext(dest)
    me = os.path.abspath(ph.path)
    original = os.path.normcase(os.path.realpath(me)).casefold()
    n = 1
    with _taken_lock:
        while True:
            key = os.path.normcase(os.path.abspath(dest)).casefold()
            owner = _taken.get(key)
            propio = os.path.normcase(os.path.realpath(dest)).casefold() == original
            if not propio and (owner is None or owner == me):
                if reserve:
                    _taken[key] = me
                return dest
            n += 1
            dest = f"{stem} ({n}){ext}"


def _exif_without_gps(src):
    """EXIF de cámara (modelo, exposición, fecha) sin ubicación."""
    if src.lower().endswith(core.HEIF_EXTS):
        ex = core.heif_exif(src)  # PIL no abre HEIC: se lee del contenedor
        if ex is None:
            raise ValueError("el HEIC no trae EXIF")
    else:
        with Image.open(src) as im:
            ex = im.getexif()
    ex.pop(0x8825, None)                 # GPSInfo
    ex[0x0112] = 1                       # la orientación ya se aplicó a los píxeles
    sub = ex.get_ifd(0x8769)
    sub.pop(0x927C, None)                # MakerNote: formato privado, puede traer de todo
    return ex.tobytes()


FORMATO_DE = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WebP"}


def overwrites(ph, ex: ed.Export):
    """Si guardar esta foto reemplaza el original. Los HEIC no: la suite no los sabe escribir, así que
    salen siempre como copia."""
    return ex.overwrite and os.path.splitext(ph.path)[1].lower() in FORMATO_DE


def save_over(img, ex: ed.Export, path):
    """Reemplaza la foto original, en su mismo formato. El original va antes a la papelera; si no se
    puede (un pendrive sin papelera, un archivo en uso), da error y queda como estaba."""
    dest = os.path.realpath(path) if os.path.islink(path) else path
    fmt = FORMATO_DE[os.path.splitext(path)[1].lower()]
    save_image(img, replace(ex, fmt=fmt), dest, path, trash=True)


def save_image(img, ex: ed.Export, dest, src, trash=False):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    kw = {}
    if ex.keep_exif and ex.fmt != "PNG":
        try:
            kw["exif"] = _exif_without_gps(src)
        except Exception:
            pass
    # Un temporal por hilo: si dos trabajos guardan la misma foto a la vez, no escriben el mismo archivo.
    tmp = f"{dest}.{os.getpid()}-{threading.get_ident()}.parcial"
    if ex.fmt == "JPEG":
        # 4:4:4 a calidad alta: sin submuestreo de color, los rojos y bordes de la pintura no se "corren".
        img.save(tmp, "JPEG", quality=ex.quality, optimize=True, progressive=True,
                 subsampling=0 if ex.quality >= 90 else 2, **kw)
    elif ex.fmt == "WebP":
        img.save(tmp, "WEBP", quality=ex.quality, method=6, **kw)
    else:
        img.save(tmp, "PNG", optimize=True)
    try:
        if trash:
            shutil.copymode(dest, tmp)
            sistema.a_la_papelera(dest)
        os.replace(tmp, dest)  # nunca queda un archivo a medio escribir con el nombre final
    except Exception:          # GLib.Error, si falla la papelera de Linux
        if not trash or os.path.exists(dest):    # si el original ya no está, lo tapado no se borra
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise


class Ctx:
    """Modelos propios de cada hilo de trabajo (se cargan al primer uso)."""

    def __init__(self, threads, spin):
        self.threads, self.spin = threads, spin
        self._det = self._lama = None
        self._lama_missing = False

    @property
    def cargado(self):
        return self._det is not None or self._lama is not None

    @property
    def det(self):
        if self._det is None:
            self._det = core.PlateDetector(threads=self.threads, spin=self.spin)
        return self._det

    @property
    def lama(self):
        if self._lama is None and not self._lama_missing:
            try:
                self._lama = inpaint.Lama(threads=self.threads, spin=self.spin)
            except FileNotFoundError:
                self._lama_missing = True  # sin modelo: "ia" cae en el relleno suave
        return self._lama


def ensure_patches(ph, img, method, ctx):
    if method not in FILL:
        return
    for b in list(ph.boxes or []):
        k = patch_key(method, b)
        if k not in ph.patches:
            ph.patches[k] = inpaint.make_patch(img, b, method, ctx.lama if method == "ia" else None)


def cover(img, ph, method):
    """La foto con las patentes tapadas según el método."""
    boxes = list(ph.boxes or [])
    if method in FILL:
        return inpaint.paste(img, [ph.patches.get(patch_key(method, b)) for b in boxes])
    return core.apply(img, boxes, method)


def final_image(img, ph, cfg: Settings):
    return ed.scale(ed.render(cover(img, ph, cfg.method), ph.edits), cfg.export)


_detect_lock = threading.Lock()


def process(kind, ph, cfg: Settings, ctx: Ctx):
    """Ejecuta un trabajo en el hilo actual y devuelve un dict con lo que cambió."""
    if kind != "detect":
        return _process(kind, ph, cfg, ctx)
    # La foto que se está mirando se adelanta en la cola con un segundo trabajo «detect». Si los dos
    # caen en hilos distintos a la vez, sin esto la foto se analizaba y se guardaba dos veces.
    with _detect_lock:
        if ph.detected or ph.detecting:
            return {"dup": True}  # ya la analizó (o la está analizando) el otro trabajo
        ph.detecting = True
    try:
        return _process(kind, ph, cfg, ctx)
    finally:
        ph.detecting = False


def _thumb(img):
    t = ImageOps.fit(img, (64, 48))
    return t.tobytes(), t.width, t.height


def _nothing_to_do(img, ph, ex):
    """La foto quedaría igual: sin patentes, sin ediciones y del mismo tamaño."""
    return not ph.boxes and ph.edits == ed.Edits() and ed.scale(img, ex).size == img.size


def _process(kind, ph, cfg, ctx):
    with ph.lock:
        return _process_locked(kind, ph, cfg, ctx)


def _process_locked(kind, ph, cfg, ctx):
    r = {}
    img = core.load_image(ph.path).convert("RGB")
    ph.size = img.size
    if kind == "detect":
        ph.boxes = ctx.det.detect(img)
        ph.detected = True
        r["boxes"] = True
        r["thumb"] = _thumb(img)
        if cfg.export.auto_straighten and not ph.edits.straighten:
            tilt = ed.detect_tilt(img)
            if tilt:
                ph.edits.straighten = tilt
                r["tilt"] = tilt
    if kind == "tilt":
        r["tilt"] = ed.detect_tilt(ed.orient(img, ed.Edits(rot=ph.edits.rot, flip=ph.edits.flip)))
        return r
    if ph.boxes is not None:
        ensure_patches(ph, img, cfg.method, ctx)
        r["patches"] = True
    if kind == "save" or (kind == "detect" and ph.auto_save):
        ex = replace(cfg.export)     # que no cambie a mitad de camino
        if ex.overwrite and _nothing_to_do(img, ph, ex):
            r["saved"], r["untouched"] = ph.path, True     # reescribirla solo le haría perder calidad
        elif overwrites(ph, ex):
            out = final_image(img, ph, cfg)
            save_over(out, ex, ph.path)
            # El archivo ya trae los cambios: si quedaran anotados, volver a guardar los aplicaría dos veces.
            ph.boxes, ph.patches, ph.edits, ph.size = [], {}, ed.Edits(), out.size
            ph.replaced = True
            r["saved"], r["replaced"], r["thumb"] = ph.path, True, _thumb(out)
        else:
            dest = destination(ph, ex)
            save_image(final_image(img, ph, cfg), ex, dest, ph.path)
            r["saved"] = dest
    return r


class Pool:
    """Cola con prioridad atendida por N hilos. Cambiar de perfil no corta la foto
    en curso: los hilos viejos terminan la suya y se retiran, y entran hilos nuevos."""

    def __init__(self, cfg: Settings, post):
        self.cfg, self.post = cfg, post
        self.q = queue.PriorityQueue()
        self.seq = itertools.count()
        self.gen = 0
        self.lock = threading.Lock()
        self.spawn()

    def spawn(self):
        p = PROFILES[self.cfg.profile]
        with self.lock:
            self.gen += 1
            gen = self.gen
        cv2.setNumThreads(p["threads"])
        for i in range(p["workers"]):
            threading.Thread(target=self._run, args=(gen, p), daemon=True, name=f"trabajo-{gen}-{i}").start()

    def set_profile(self, name):
        if name != self.cfg.profile:
            self.cfg.profile = name
            self.spawn()

    def submit(self, prio, kind, ph):
        self.q.put((prio, next(self.seq), kind, ph))

    def drain(self):
        items = []
        while True:
            try:
                items.append(self.q.get_nowait())
            except queue.Empty:
                return items

    def _run(self, gen, p):
        sistema.lower_thread_priority(p["nice"], p["idle_io"])
        ctx, ultimo = Ctx(p["threads"], p["spin"]), time.monotonic()
        while self.gen == gen:
            try:
                job = self.q.get(timeout=0.3)
            except queue.Empty:
                if ctx.cargado and time.monotonic() - ultimo > SOLTAR_MODELOS:
                    ctx = Ctx(p["threads"], p["spin"])
                    sistema.devolver_memoria()
                continue
            if self.gen != gen:
                self.q.put(job)  # que lo tome un hilo del perfil nuevo
                break
            _prio, _seq, kind, ph = job
            try:
                r = process(kind, ph, self.cfg, ctx)
            except Exception as ex:
                r = {"error": str(ex) or ex.__class__.__name__}
            self.post(kind, ph, r)
            ultimo = time.monotonic()
            if p["pause"]:
                time.sleep(p["pause"])
