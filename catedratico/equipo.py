"""Escaneo de la compu, para que cada programa reparta el trabajo según dónde corre.

Se hace al abrir la suite (tarda milésimas) y no se guarda: así nunca queda viejo si cambia
la memoria, se clona el disco o la carpeta portable de Windows pasa a otra PC.

De acá salen los perfiles de esfuerzo. Las reglas vienen de mediciones con los modelos de
verdad en dos equipos: una i7-13620H (6 núcleos P con HT + 4 E, 14 GB) y la misma limitada a
4 núcleos y 8 hilos, como una i5-1035G1. Para otras compus son una estimación razonable a
partir de esas dos, no una medición."""

import ctypes
import os
import platform
import re
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Equipo:
    cpu: str              # nombre comercial del procesador ("" si no se sabe)
    hilos: int            # todos los hilos disponibles
    rapidos: int          # núcleos físicos de alto rendimiento (todos, si no es híbrido)
    hilos_rapidos: int    # los hilos de esos núcleos
    lentos: int           # núcleos de bajo consumo (E)
    ram_gb: float         # 0 si no se pudo saber
    sistema: str

    @property
    def nucleos(self):
        return self.rapidos + self.lentos


# --- Linux ------------------------------------------------------------------------------

def _lista(texto):
    """«0-3,8» -> {0, 1, 2, 3, 8} (el formato de /sys)."""
    out = set()
    for parte in texto.strip().split(","):
        if parte:
            a, _guion, b = parte.partition("-")
            out.update(range(int(a), int(b or a) + 1))
    return out


def _leer(ruta):
    try:
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def _nombre_cpu(texto):
    """«13th Gen Intel(R) Core(TM) i7-13620H» -> «Intel Core i7-13620H»."""
    texto = re.sub(r"\((R|TM|C)\)|\b\d+th Gen\b|\bCPU\b|\bProcessor\b|@.*$|\bwith Radeon.*$|\b\d+-Core\b",
                   " ", texto, flags=re.I)
    return re.sub(r"\s+", " ", texto).strip()


def _nucleos_linux(cpus, raiz="/"):
    """{cpu: núcleo físico}, y el conjunto de CPU de bajo consumo."""
    base = os.path.join(raiz, "sys/devices/system/cpu")
    nucleo, capacidad = {}, {}
    for c in cpus:
        hermanos = _leer(f"{base}/cpu{c}/topology/thread_siblings_list")
        nucleo[c] = min(_lista(hermanos)) if hermanos.strip() else c
        cap = _leer(f"{base}/cpu{c}/cpu_capacity").strip()
        if cap.isdigit():
            capacidad[c] = int(cap)
    lentas = _lista(_leer(os.path.join(raiz, "sys/devices/cpu_atom/cpus")))   # Intel híbridos
    if not lentas and capacidad:                                              # ARM big.LITTLE
        tope = max(capacidad.values())
        lentas = {c for c, v in capacidad.items() if v < tope * 0.7}
    return nucleo, lentas & set(cpus)


def _escanear_linux(raiz="/", cpus=None):
    if cpus is None:
        try:
            cpus = os.sched_getaffinity(0)   # respeta taskset y contenedores
        except (AttributeError, OSError):
            cpus = set(range(os.cpu_count() or 1))
    nucleo, lentas = _nucleos_linux(cpus, raiz)
    rapidas = set(cpus) - lentas
    if not rapidas:       # solo núcleos E disponibles: son los rápidos de esta compu
        rapidas, lentas = lentas, set()
    info = _leer(os.path.join(raiz, "proc/cpuinfo"))
    m = re.search(r"^(?:model name|Model|Hardware)\s*:\s*(.+)$", info, re.M)
    mem = re.search(r"^MemTotal:\s+(\d+) kB", _leer(os.path.join(raiz, "proc/meminfo")), re.M)
    return Equipo(cpu=_nombre_cpu(m.group(1)) if m else "", hilos=len(cpus),
                  rapidos=len({nucleo[c] for c in rapidas}), hilos_rapidos=len(rapidas),
                  lentos=len({nucleo[c] for c in lentas}),
                  ram_gb=int(mem.group(1)) / 2**20 if mem else 0.0, sistema="Linux")


# --- Windows ----------------------------------------------------------------------------

def _nucleos_windows(datos):
    """Lee la respuesta de GetLogicalProcessorInformationEx: [(clase de eficiencia, hilos)],
    un elemento por núcleo físico. Clase más alta = núcleo más rápido."""
    out, i = [], 0
    while i + 8 <= len(datos):
        relacion = int.from_bytes(datos[i:i + 4], "little")
        largo = int.from_bytes(datos[i + 4:i + 8], "little")
        if largo <= 0:
            break
        if relacion == 0:                      # RelationProcessorCore
            clase = datos[i + 9]
            grupos = int.from_bytes(datos[i + 30:i + 32], "little")
            hilos = 0
            for g in range(max(1, grupos)):
                mascara = int.from_bytes(datos[i + 32 + 16 * g:i + 40 + 16 * g], "little")
                hilos += mascara.bit_count()
            out.append((clase, hilos))
        i += largo
    return out


def _escanear_windows():
    k32 = ctypes.windll.kernel32
    largo = ctypes.c_ulong(0)
    k32.GetLogicalProcessorInformationEx(0, None, ctypes.byref(largo))
    datos = ctypes.create_string_buffer(max(1, largo.value))
    nucleos = []
    if k32.GetLogicalProcessorInformationEx(0, datos, ctypes.byref(largo)):
        nucleos = _nucleos_windows(datos.raw[:largo.value])
    if not nucleos:
        n = os.cpu_count() or 1
        nucleos = [(0, 1)] * n
    tope = max(c for c, _h in nucleos)
    rapidos = [h for c, h in nucleos if c == tope]
    lentos = [h for c, h in nucleos if c < tope]

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("free", ctypes.c_ulonglong), ("page_total", ctypes.c_ulonglong),
                    ("page_free", ctypes.c_ulonglong), ("virt_total", ctypes.c_ulonglong),
                    ("virt_free", ctypes.c_ulonglong), ("ext_free", ctypes.c_ulonglong)]

    mem = MemoryStatus()
    mem.length = ctypes.sizeof(mem)
    ram = mem.total / 2**30 if k32.GlobalMemoryStatusEx(ctypes.byref(mem)) else 0.0
    nombre = ""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            nombre = _nombre_cpu(winreg.QueryValueEx(k, "ProcessorNameString")[0])
    except (ImportError, OSError):
        pass
    return Equipo(cpu=nombre, hilos=sum(rapidos) + sum(lentos), rapidos=len(rapidos),
                  hilos_rapidos=sum(rapidos), lentos=len(lentos), ram_gb=ram, sistema="Windows")


def escanear():
    try:
        return _escanear_windows() if sys.platform == "win32" else _escanear_linux()
    except Exception:   # un equipo raro no tiene que impedir que la app abra
        n = os.cpu_count() or 2
        return Equipo(cpu="", hilos=n, rapidos=max(1, n // 2), hilos_rapidos=n, lentos=0, ram_gb=0.0,
                      sistema=platform.system())


_actual = None


def actual():
    global _actual
    if _actual is None:
        _actual = escanear()
    return _actual


# --- disco --------------------------------------------------------------------------------

def _es_ssd_linux(ruta):
    dev = os.stat(ruta).st_dev
    ids = f"{os.major(dev)}:{os.minor(dev)}"
    if os.major(dev) == 0:   # btrfs y otros no dicen el disco: se busca por el punto de montaje
        ids = ""
        for linea in _leer("/proc/self/mountinfo").splitlines():
            campos, _sep, resto = linea.partition(" - ")
            origen = resto.split()[1] if len(resto.split()) > 1 else ""
            if campos.split()[2] == f"0:{os.minor(dev)}" and origen.startswith("/dev/"):
                real = os.stat(origen).st_rdev
                ids = f"{os.major(real)}:{os.minor(real)}"
                break
    if not ids:
        return None
    base = os.path.realpath(f"/sys/dev/block/{ids}")
    for d in (base, os.path.dirname(base)):   # la partición no lo dice; su disco sí
        valor = _leer(os.path.join(d, "queue/rotational")).strip()
        if valor:
            return valor == "0"
    return None


def _es_ssd_windows(ruta):
    """IOCTL_STORAGE_QUERY_PROPERTY con StorageDeviceSeekPenaltyProperty (no pide permisos)."""
    unidad = os.path.splitdrive(os.path.abspath(ruta))[0]
    if len(unidad) != 2:
        return None          # carpeta de red
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    k32.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                    ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k32.CreateFileW(rf"\\.\{unidad}", 0, 3, None, 3, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        return None
    try:
        pregunta = (ctypes.c_uint32 * 3)(7, 0, 0)
        respuesta = (ctypes.c_ubyte * 12)()
        leidos = ctypes.c_uint32(0)
        ok = k32.DeviceIoControl(h, 0x2D1400, pregunta, 12, respuesta, 12, ctypes.byref(leidos), None)
        return respuesta[8] == 0 if ok and leidos.value >= 9 else None
    finally:
        k32.CloseHandle(h)


def es_ssd(ruta):
    """True, False, o None si no se puede saber (carpetas de red, por ejemplo)."""
    try:
        return _es_ssd_windows(ruta) if sys.platform == "win32" else _es_ssd_linux(ruta)
    except Exception:
        return None


# --- perfiles de esfuerzo -------------------------------------------------------------------

RAM_SISTEMA = 2.0     # GB que se dejan para el escritorio
RAM_RELLENO = 1.2     # GB que ocupa cada foto en curso en Chau Patente


def _tope_ram(e, por_foto):
    return max(1, int((e.ram_gb - RAM_SISTEMA) // por_foto)) if e.ram_gb else 99


def perfiles_relleno(e):
    """Chau Patente (LaMa 512x512). Lo que se midió, en rellenos por segundo (fotos x hilos):
      i7, 6 P + 4 E:   1x6 0,52 | 2x3 0,65 | 3x4 0,80 | 4x4 0,75-0,85
      4 núcleos con HT: 1x3 0,47 | 1x4 0,54 | 1x8 0,53 | 2x2 0,59 | 2x4 0,67 | 4x1 0,62
    De ahí las reglas:
      - Varias fotos a la vez rinden más que muchos hilos por foto; 4 hilos por foto es el punto justo.
      - Se ocupan todos los hilos de los núcleos rápidos y ninguno de los E: uno E tarda 3 veces
        más y hace esperar a los demás (además, quedan libres para el escritorio).
      - Cada foto en curso ocupa ~1 GB, así que la RAM pone el tope.
      - "spin" no acelera y gasta CPU esperando: apagado."""
    t, ram = e.hilos_rapidos, _tope_ram(e, RAM_RELLENO)

    def ajustar(fotos, hilos, total):
        if fotos > ram:      # no entran tantas fotos: las que entran usan más hilos
            fotos = ram
            hilos = min(6, max(1, e.rapidos), max(1, total // fotos))
        return dict(workers=fotos, threads=hilos)

    if t >= 8:
        maximo = ajustar(min(6, t // 4), 4, t)
    elif t >= 4:
        maximo = ajustar(2, t // 2, t)
    else:
        maximo = ajustar(1, max(1, t), t)
    mitad = t // 2           # la otra mitad queda para lo que se esté usando al lado
    if mitad >= 6:
        fotos = min(4, max(2, mitad // 4))
        normal = ajustar(fotos, min(4, mitad // fotos), mitad)
    else:
        normal = ajustar(1, min(3, max(1, mitad)), mitad)
    return {
        "Máximo esfuerzo": dict(maximo, nice=0, idle_io=False, spin=False, pause=0.0),
        "Normal": dict(normal, nice=10, idle_io=False, spin=False, pause=0.0),
        # Casi invisible: un solo hilo (el más eficiente por núcleo), nice 19 y descansos.
        "Leve": dict(workers=1, threads=1, nice=19, idle_io=True, spin=False, pause=0.5),
    }


def perfiles_filtro(e):
    """Filtrando La Voiture (CLIP ViT-B/32 int8). Fotos por segundo (fotos a la vez x hilos):
      i7, 6 P + 4 E:   1x1 21 | 1x4 31 | 2x1 40 | 4x1 75 | 6x1 103 | 6x2 103 | 8x1 110
      4 núcleos con HT: 2x1 34 | 3x1 45 | 4x1 54 | 6x1 57 | 8x1 59
    Una foto por núcleo rápido es el punto justo: más hilos o más fotos casi no suman."""
    n = e.rapidos
    normal = 1 if n < 4 else 2 if n < 12 else min(4, n // 4)
    return {
        "Máximo": dict(workers=max(1, min(8, n)), threads=1, nice=0, idle_io=False, pause=0.0),
        "Normal": dict(workers=normal, threads=1, nice=10, idle_io=False, pause=0.0),
        "Leve": dict(workers=1, threads=1, nice=19, idle_io=True, pause=0.05),
    }


def lectores(e, carpeta):
    """Late, Nola: cuántos archivos comparar a la vez. En un disco de platos (o si no se
    sabe) uno solo, porque varios lo harían ir y venir; en un SSD conviene repartir."""
    return max(1, min(4, e.nucleos // 2)) if es_ssd(carpeta) else 1
