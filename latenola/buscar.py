"""Late, Nola sin GUI: busca archivos con el mismo nombre dentro de una carpeta (y todas
sus subcarpetas), compara sus contenidos para saber si son copias idénticas y, si se pide,
manda a la papelera las copias idénticas de más (siempre queda una de cada contenido)."""

import hashlib
import json
import os
import stat
from dataclasses import asdict, dataclass

from catedratico import sistema
from catedratico.idioma import N_, _

CHUNK = 1 << 20


@dataclass
class File:
    path: str
    size: int
    mtime: float
    ino: tuple = ()       # (dispositivo, inodo): dos nombres del mismo archivo (enlace duro) no ocupan doble
    version: str = ""     # letra de versión para mostrar; vacía si son todas iguales
    cls: str = ""         # clase de contenido dentro del grupo (misma letra = mismo contenido)
    error: str = ""
    trash: bool = False   # marcada para la papelera


class Group:
    """Archivos que se llaman igual (sin distinguir mayúsculas)."""

    __slots__ = ("name", "key", "files", "state", "versions", "wasted")

    def __init__(self, files):
        self.files = sorted(files, key=lambda f: f.path.casefold())
        self.name = os.path.basename(self.files[0].path)
        self.key = self.name.casefold()
        self.state = "pendiente"   # pendiente / iguales / distintas / mezcla
        self.versions = 0
        self.wasted = 0            # bytes en copias idénticas de más

    @property
    def size(self):
        return sum(f.size for f in self.files)

    @property
    def needs_hash(self):
        """Solo hace falta leer contenidos si hay al menos dos del mismo tamaño."""
        sizes = [f.size for f in self.files]
        return len(set(sizes)) < len(sizes)


def scan(folder, cancelled=lambda: False):
    """Devuelve (grupos de nombres repetidos, cantidad de archivos revisados).
    Saltea archivos y carpetas ocultos (empiezan con punto o, en Windows, tienen ese atributo),
    enlaces simbólicos y uniones de carpetas (junctions)."""
    by_name = {}
    total = 0
    for root, dirs, files in os.walk(folder):
        if cancelled():
            return None, total
        dirs[:] = sorted(d for d in dirs if not sistema.saltear_carpeta(root, d))
        for name in files:
            path = os.path.join(root, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if not stat.S_ISREG(st.st_mode) or sistema.oculto(name, st):
                continue
            total += 1
            by_name.setdefault(name.casefold(), []).append(File(path, st.st_size, st.st_mtime,
                                                                 (st.st_dev, st.st_ino) if st.st_ino else (path,)))
    groups = [Group(fs) for fs in by_name.values() if len(fs) > 1]
    for g in groups:
        if not g.needs_hash:
            _finish(g, {id(f): ("tamaño", f.size) for f in g.files})
    return groups, total


def _hash(path, cancelled):
    h = hashlib.blake2b(digest_size=16)
    with open(path, "rb") as f:
        while chunk := f.read(CHUNK):
            if cancelled():
                raise InterruptedError
            h.update(chunk)
    return h.digest()


def compare(group, cancelled=lambda: False):
    """Agrupa por contenido: primero por tamaño (gratis) y, entre los del mismo tamaño,
    por una huella del contenido completo."""
    by_size = {}
    for f in group.files:
        by_size.setdefault(f.size, []).append(f)
    keys = {}
    for size, fs in by_size.items():
        if len(fs) == 1:
            keys[id(fs[0])] = ("tamaño", size)
            continue
        seen = {}  # enlaces duros: el mismo archivo con dos nombres, no hace falta leerlo dos veces
        for f in fs:
            try:
                if f.ino not in seen:
                    seen[f.ino] = _hash(f.path, cancelled)
                keys[id(f)] = ("contenido", size, seen[f.ino])
            except InterruptedError:
                raise
            except OSError as ex:
                f.error = ex.strerror or str(ex)
                keys[id(f)] = ("error", f.path)
    _finish(group, keys)


def _finish(group, keys):
    letters, inodes = {}, {}
    for f in group.files:
        k = keys[id(f)]
        if k not in letters:
            n = len(letters)
            letters[k] = chr(ord("A") + n) if n < 26 else str(n + 1)
        f.version = f.cls = letters[k]
        inodes.setdefault(k, set()).add(f.ino or f.path)
    group.versions = len(letters)
    sizes = {keys[id(f)]: f.size for f in group.files}
    # Espacio de más: copias idénticas que son archivos distintos en el disco.
    group.wasted = sum((len(i) - 1) * sizes[k] for k, i in inodes.items() if k[0] != "error")
    if group.versions == 1:
        group.state = "iguales"
        for f in group.files:
            f.version = ""
    elif group.versions == len(group.files):
        group.state = "distintas"
    else:
        group.state = "mezcla"


def describe(group):
    n = len(group.files)
    if group.state == "pendiente":
        return _("{n} copias · comparando…", n=n)
    if group.state == "iguales":
        text = _("{n} copias idénticas", n=n)
    elif group.state == "distintas":
        return _("{n} archivos distintos", n=n)
    else:
        text = _("{n} copias · {versiones} versiones distintas", n=n, versiones=group.versions)
    marked = sum(1 for f in group.files if f.trash)
    return text + (_(" · {n} a la papelera", n=marked) if marked else "")


# --- copias de más -------------------------------------------------------------------

def classes(group):
    """Clase de contenido -> archivos con ese contenido (sin los que no se pudieron leer)."""
    out = {}
    for f in group.files:
        if not f.error:
            out.setdefault(f.cls, []).append(f)
    return out


def markable(group, f):
    """Solo se pueden tirar copias idénticas: tiene que haber otra con el mismo contenido."""
    return group.state != "pendiente" and not f.error and len(classes(group).get(f.cls, ())) > 1


def _inside(path, folder):
    return bool(folder) and (path + os.sep).startswith(folder.rstrip(os.sep) + os.sep)


# Qué copias idénticas van a la papelera
MODES = {
    "subcarpetas": N_("Solo las sueltas de arriba"),
    "una": N_("Todas menos una"),
}
MODE_HELP = {
    "subcarpetas": N_("Van a la papelera las copias que están sueltas directamente en la carpeta elegida, "
                      "si hay otra igual en alguna subcarpeta.\nLas de subcarpetas no se tocan: ahí ya están "
                      "ordenadas por categoría (aunque estén en más de una)."),
    "una": N_("De cada contenido queda una sola copia: la de la carpeta preferida; si no, la de ruta más "
              "corta y, si empatan, la más antigua."),
}


def depth(f, root):
    """0 = suelta en la carpeta elegida; 1 o más = dentro de subcarpetas."""
    rel = os.path.relpath(os.path.dirname(f.path), root)
    return 0 if rel == "." else rel.count(os.sep) + 1


def keep_order(f, prefer=None):
    """Cuál se conserva: la de la carpeta preferida; si no, la de ruta más corta (en
    «Backup» y «Backup (copia)», la del original) y, a igualdad, la más antigua."""
    return (not _inside(f.path, prefer), len(f.path), f.mtime, f.path.casefold())


def auto_mark(group, root, mode="subcarpetas", prefer=None):
    """Tilda las copias idénticas de más según el criterio:
    - «subcarpetas»: las sueltas arriba (en `root`) si hay otra igual en una subcarpeta;
      las de subcarpetas se conservan todas.
    - «una»: todas menos una de cada contenido."""
    for f in group.files:
        f.trash = False
    if group.state == "pendiente":
        return
    for fs in classes(group).values():
        if len(fs) < 2:
            continue
        if mode == "subcarpetas":
            top = [f for f in fs if depth(f, root) == 0]
            if len(top) < len(fs):
                for f in top:
                    f.trash = True
                continue
            # Todas sueltas arriba (mismo nombre con otras mayúsculas): queda una.
            prefer_here = None
        else:
            prefer_here = prefer
        keep = min(fs, key=lambda f: keep_order(f, prefer_here))
        for f in fs:
            f.trash = f is not keep


def set_trash(group, f, value):
    """Marca o desmarca una. Devuelve False si no se puede: no es una copia idéntica, o
    sería la última que queda de su contenido."""
    if not value:
        f.trash = False
        return True
    if not markable(group, f):
        return False
    if not any(o is not f and not o.trash for o in classes(group)[f.cls]):
        return False
    f.trash = True
    return True


def marked(groups):
    return [(g, f) for g in groups for f in g.files if f.trash]


def freed(groups):
    """Bytes que se liberan (un enlace duro a una copia que se queda no libera nada)."""
    total, counted = 0, set()
    for g in groups:
        kept = {f.ino for f in g.files if not f.trash}
        for f in g.files:
            if f.trash and f.ino not in kept and f.ino not in counted:
                counted.add(f.ino)
                total += f.size
    return total


def _same(f):
    try:
        st = os.lstat(f.path)
    except OSError:
        return False
    return stat.S_ISREG(st.st_mode) and st.st_size == f.size and st.st_mtime == f.mtime


def trash_file(group, f):
    """A la papelera (se puede recuperar), después de comprobar que el archivo sigue igual
    que cuando se comparó y que la copia que se conserva sigue ahí."""
    if not f.trash or not markable(group, f):
        raise RuntimeError(_("no es una copia de más"))
    if not _same(f):
        raise RuntimeError(_("cambió desde que se comparó; volvé a abrir la carpeta"))
    if not any(_same(o) for o in classes(group)[f.cls] if not o.trash):
        raise RuntimeError(_("no se encontró la copia que se conserva; no se tocó"))
    sistema.a_la_papelera(f.path)


def drop_files(group, gone):
    """Saca del grupo los archivos que ya no están. Devuelve False si el nombre ya no
    está repetido."""
    gone = {id(f) for f in gone}
    group.files = [f for f in group.files if id(f) not in gone]
    if len(group.files) < 2:
        return False
    _finish(group, {id(f): ("error", f.path) if f.error else ("clase", f.cls) for f in group.files})
    for f in group.files:
        f.trash = False
    return True


@dataclass
class Settings:
    last_folder: str = ""
    order: str = "nombre"
    mode: str = "subcarpetas"   # qué copias idénticas se tildan (ver MODES)

    PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
                        "late-nola", "ajustes.json")

    @classmethod
    def load(cls):
        s = cls()
        try:
            with open(cls.PATH, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return s
        for k, v in d.items():
            if hasattr(s, k) and isinstance(v, str):
                setattr(s, k, v)
        return s

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.PATH), exist_ok=True)
            with open(self.PATH, "w", encoding="utf-8") as f:
                json.dump(asdict(self), f, indent=1)
        except OSError:
            pass
