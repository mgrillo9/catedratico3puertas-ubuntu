"""Lo que corre en segundo plano, sin GUI: buscar fotos, analizarlas con varios hilos
según el esfuerzo elegido, y mover o mandar a la papelera."""

import errno
import itertools
import json
import os
import queue
import shutil
import threading
import time
from dataclasses import asdict, dataclass

from catedratico import equipo, sistema
from catedratico.idioma import N_

from . import ia

IMAGE_EXTS = {".jpg", ".jpeg", ".jpe", ".jfif", ".png", ".webp", ".heic", ".heif", ".avif",
              ".bmp", ".tif", ".tiff", ".gif", ".jxl"}
RAW_EXTS = {".dng", ".cr2", ".cr3", ".crw", ".nef", ".nrw", ".arw", ".srf", ".sr2", ".raf", ".orf",
            ".rw2", ".pef", ".srw", ".x3f", ".3fr", ".iiq", ".rwl"}
SIDECAR_EXTS = {".xmp", ".pp3", ".dop", ".aae", ".on1", ".acr"}
# Si hay varios archivos con el mismo nombre (IMG_1.JPG + IMG_1.CR2 + IMG_1.xmp), se analiza
# el primero de esta lista y los demás lo acompañan a donde vaya.
_RANK = [{".jpg", ".jpeg", ".jpe", ".jfif"}, {".heic", ".heif"}, IMAGE_EXTS, RAW_EXTS]

# Cada perfil: cuántas fotos a la vez (workers), hilos de IA por foto, prioridad de CPU
# (nice 0..19), disco en modo "solo si está libre" y una pausa entre fotos. Se calculan para
# esta compu: ver equipo.perfiles_filtro.
PROFILES = equipo.perfiles_filtro(equipo.actual())
N_("Máximo"), N_("Normal"), N_("Leve")
SOLTAR_MODELOS = 60.0   # tras este rato sin fotos, cada hilo suelta su modelo (~300 MB)
# Con fotos de prueba (autos por fuera/dentro/motor/detalles contra personas, comida,
# paisajes, otros vehículos, documentos): 0,4 acierta ~96% de los autos y ~98-100% del
# resto. Se prefiere errar hacia "auto": mover una de más es mejor que tirar una buena.
DEFAULT_THRESHOLD = 0.4


@dataclass
class Settings:
    profile: str = "Normal"
    threshold: float = DEFAULT_THRESHOLD
    recursive: bool = False
    companions: bool = True
    order: str = "nombre"
    last_src: str = ""
    last_dest: str = ""

    CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    PATH = os.path.join(CONFIG, "filtrando-la-voiture", "ajustes.json")
    OLD_PATH = os.path.join(CONFIG, "filtra-autos", "ajustes.json")  # antes se llamaba Filtra Autos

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
        for k, v in d.items():
            if hasattr(s, k) and isinstance(v, type(getattr(s, k))):
                setattr(s, k, v)
        if s.profile not in PROFILES:
            s.profile = "Normal"
        s.threshold = min(0.95, max(0.05, float(s.threshold)))
        return s

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.PATH), exist_ok=True)
            with open(self.PATH, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, indent=1)
        except OSError:
            pass


class Item:
    """Una foto (y los archivos que la acompañan)."""

    __slots__ = ("path", "root", "companions", "size", "prob", "phrase", "error", "manual", "thumb",
                 "key", "done")

    def __init__(self, path, root, companions=()):
        self.path = path
        self.root = root
        self.companions = list(companions)
        self.size = 0
        self.prob = None       # probabilidad de auto según la IA (None = sin analizar)
        self.phrase = ""       # la frase que más se le parece (para el tooltip)
        self.error = None
        self.manual = None     # None = lo que diga la IA; True/False = elegido a mano
        self.thumb = None      # (bytes RGB, ancho, alto)
        self.done = False      # ya se movió o se mandó a la papelera
        self.key = _natural(os.path.relpath(path, root))

    @property
    def files(self):
        return [self.path] + self.companions

    @property
    def rel(self):
        return os.path.relpath(self.path, self.root)

    def is_car(self, threshold):
        return self.manual if self.manual is not None else (self.prob or 0.0) >= threshold


def _natural(s):
    """IMG_2 antes que IMG_10."""
    import re
    return [(0, int(t), "") if t.isdigit() else (1, 0, t) for t in re.split(r"(\d+)", s.casefold())]


def _group_key(name):
    """IMG_1.JPG, IMG_1.CR2, IMG_1.xmp y también IMG_1.CR2.xmp (darktable) -> «img_1»."""
    root, ext = os.path.splitext(name)
    if ext.lower() in SIDECAR_EXTS:
        r2, e2 = os.path.splitext(root)
        if e2.lower() in IMAGE_EXTS or e2.lower() in RAW_EXTS:
            root = r2
    return root.casefold()


def _rank(path):
    ext = os.path.splitext(path)[1].lower()
    return next((i for i, group in enumerate(_RANK) if ext in group), len(_RANK))


def scan(folder, recursive=False, companions=True):
    """Devuelve (fotos, cantidad de archivos que no son fotos y se dejan como están)."""
    items, ignored = [], 0
    dirs = [folder]
    while dirs:
        d = dirs.pop()
        try:
            entries = sorted(os.scandir(d), key=lambda e: e.name)
        except OSError:
            continue
        groups = {}
        for e in entries:
            try:
                if sistema.oculto(e.name, e.stat(follow_symlinks=False)) or e.is_junction():
                    continue
                if e.is_dir(follow_symlinks=False):
                    if recursive:
                        dirs.append(e.path)
                    continue
                if not e.is_file(follow_symlinks=False):
                    continue
            except OSError:
                continue
            groups.setdefault(_group_key(e.name) if companions else e.name, []).append(e.path)
        for paths in groups.values():
            imgs = sorted((p for p in paths if _rank(p) < len(_RANK)), key=lambda p: (_rank(p), p))
            if not imgs:
                ignored += len(paths)
                continue
            it = Item(imgs[0], folder, [p for p in paths if p != imgs[0]])
            for p in it.files:
                try:
                    it.size += os.path.getsize(p)
                except OSError:
                    pass
            items.append(it)
    items.sort(key=lambda it: it.key)
    return items, ignored


def analyze(item, clf):
    img = ia.load_small(item.path)
    item.thumb = ia.thumbnail(img)
    item.prob, item.phrase = clf.classify(img)


class Pool:
    """Cola atendida por N hilos, cada uno con su propia sesión de IA. Cambiar el
    esfuerzo no corta la foto en curso: los hilos viejos terminan la suya y se
    retiran, y entran hilos nuevos con el perfil nuevo."""

    def __init__(self, profile, post):
        self.post = post
        self.q = queue.Queue()
        self.gen = 0
        self.lock = threading.Lock()
        self.profile = profile
        self.spawn()

    def spawn(self):
        p = PROFILES[self.profile]
        with self.lock:
            self.gen += 1
            gen = self.gen
        for i in range(p["workers"]):
            threading.Thread(target=self._run, args=(gen, p), daemon=True, name=f"ia-{gen}-{i}").start()

    def set_profile(self, name):
        if name != self.profile:
            self.profile = name
            self.spawn()

    def submit(self, item):
        self.q.put(item)

    def drain(self):
        n = 0
        while True:
            try:
                self.q.get_nowait()
                n += 1
            except queue.Empty:
                return n

    def _run(self, gen, p):
        sistema.lower_thread_priority(p["nice"], p["idle_io"])
        clf, ultimo = None, time.monotonic()
        while self.gen == gen:
            try:
                item = self.q.get(timeout=0.3)
            except queue.Empty:
                if clf is not None and time.monotonic() - ultimo > SOLTAR_MODELOS:
                    clf = None   # la ventana puede quedar en otro programa: no ocupar memoria de más
                    sistema.devolver_memoria()
                continue
            if self.gen != gen:
                self.q.put(item)  # que la tome un hilo del perfil nuevo
                break
            try:
                if clf is None:
                    clf = ia.Classifier(threads=p["threads"])
                analyze(item, clf)
            except Exception as ex:
                item.error = str(ex) or ex.__class__.__name__
            self.post(item)
            ultimo = time.monotonic()
            if p["pause"]:
                time.sleep(p["pause"])


# --- mover y mandar a la papelera ---------------------------------------------------

def _free_stem(dest_dir, files):
    """Un nombre base que no pise nada en el destino: IMG_1, IMG_1 (2), IMG_1 (3)…
    Se elige uno solo para todo el grupo, así la foto y su RAW siguen emparejados."""
    stem = os.path.splitext(os.path.basename(files[0]))[0]
    exts = [os.path.basename(f)[len(stem):] if os.path.basename(f).startswith(stem)
            else os.path.splitext(f)[1] for f in files]
    for k in itertools.count(1):
        s = stem if k == 1 else f"{stem} ({k})"
        targets = [os.path.join(dest_dir, s + e) for e in exts]
        if not any(os.path.lexists(t) for t in targets):
            return targets


def _move_file(src, dst):
    try:
        os.rename(src, dst)  # misma partición: instantáneo
        return
    except OSError as ex:
        if ex.errno != errno.EXDEV:
            raise
    tmp = dst + ".parcial"  # otra unidad: copiar, y recién después borrar el original
    try:
        shutil.copy2(src, tmp)
        os.rename(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    os.remove(src)


def move_item(item, dest, keep_subfolders):
    sub = os.path.relpath(os.path.dirname(item.path), item.root) if keep_subfolders else "."
    dest_dir = os.path.normpath(os.path.join(dest, sub))
    if os.path.realpath(dest_dir) == os.path.realpath(os.path.dirname(item.path)):
        return dest_dir  # ya está ahí
    os.makedirs(dest_dir, exist_ok=True)
    files = [f for f in item.files if os.path.lexists(f)]
    for src, dst in zip(files, _free_stem(dest_dir, files)):
        _move_file(src, dst)
    return dest_dir


def trash_item(item):
    """A la papelera de XFCE/freedesktop (se puede recuperar). Nunca borra de verdad:
    si la unidad no tiene papelera, falla y el archivo queda donde estaba."""
    for f in item.files:
        if os.path.lexists(f):
            sistema.a_la_papelera(f)


def run_batch(kind, items, post_progress, post_done, dest=None, keep_subfolders=False):
    """Mueve o manda a la papelera en un hilo aparte, para no trabar la ventana si
    hay que copiar a otra unidad."""

    def work():
        ok, errors = [], []
        for i, it in enumerate(items):
            try:
                if kind == "move":
                    move_item(it, dest, keep_subfolders)
                else:
                    trash_item(it)
                it.done = True
                ok.append(it)
            except Exception as ex:
                msg = getattr(ex, "message", None) or str(ex) or ex.__class__.__name__
                errors.append((it, msg))
            post_progress(i + 1, len(items))
        post_done(kind, ok, errors)

    threading.Thread(target=work, daemon=True, name=kind).start()
