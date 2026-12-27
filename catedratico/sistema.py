"""Integración con el sistema (pensado para Xubuntu/XFCE, sirve en cualquier Linux
con systemd; en Windows usa la API del sistema): prioridad de los hilos de trabajo
y bloqueo de la suspensión."""

import contextlib
import ctypes
import os
import platform
import sys
import threading

from .idioma import _

_IOPRIO_SYSCALL = {"x86_64": 251, "aarch64": 30}.get(platform.machine())
_IOPRIO_CLASS_IDLE = 3

_candado_avisos = threading.Lock()
_ya_aviso = False


@contextlib.contextmanager
def sin_avisos():
    """El onnxruntime de Debian/Ubuntu escribe cientos de líneas «Schema error»
    (inofensivas) al crear la primera sesión. Se tapa la salida de errores solo en ese
    momento. Las sesiones siguientes no avisan nada y se cargan a la vez, sin esperarse."""
    global _ya_aviso
    if _ya_aviso:
        yield
        return
    with _candado_avisos:
        try:
            saved = os.dup(2)
        except OSError:       # sin salida de errores (pythonw.exe): no hay nada que tapar
            saved = None
        null = os.open(os.devnull, os.O_WRONLY)
        try:
            if saved is not None:
                os.dup2(null, 2)
            yield
            _ya_aviso = True
        finally:
            if saved is not None:
                os.dup2(saved, 2)
                os.close(saved)
            os.close(null)


def devolver_memoria():
    """Tras soltar un modelo, glibc se guarda la memoria liberada (más de 1 GB medido).
    Esto se la devuelve al sistema; en Windows no hace falta."""
    if sys.platform.startswith("linux"):
        try:
            ctypes.CDLL(None).malloc_trim(0)
        except (AttributeError, OSError):   # otra libc (musl): no la tiene
            pass


# --- Windows ---------------------------------------------------------------------------
# Prioridad del hilo y bloqueo de la suspensión con la API del sistema. En Windows la
# prioridad es por hilo pero NO se hereda: los hilos propios de onnxruntime quedan en
# prioridad normal (con 1 hilo por foto, el perfil «Leve», todo corre en el hilo bajado).
_THREAD_MODE_BACKGROUND_BEGIN = 0x00010000   # baja CPU, disco y memoria del hilo
_ES_CONTINUOUS = 0x80000000
_ES_SYSTEM_REQUIRED = 0x00000001


def _lower_thread_priority_windows(nice, idle_io):
    try:
        k32 = ctypes.windll.kernel32
        k32.GetCurrentThread.restype = ctypes.c_void_p
        k32.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
        thread = k32.GetCurrentThread()
        if idle_io or nice >= 19:
            if not k32.SetThreadPriority(thread, _THREAD_MODE_BACKGROUND_BEGIN):
                k32.SetThreadPriority(thread, -15)   # THREAD_PRIORITY_IDLE
        elif nice >= 10:
            k32.SetThreadPriority(thread, -2)        # THREAD_PRIORITY_LOWEST
        elif nice > 0:
            k32.SetThreadPriority(thread, -1)        # THREAD_PRIORITY_BELOW_NORMAL
    except (AttributeError, OSError):
        pass


def _win_execution_state(on):
    """Pide (o suelta) que Windows no se suspenda. Vale para el hilo que llama, así que
    hay que pedirlo y soltarlo desde el mismo hilo (el de la ventana)."""
    try:
        fn = ctypes.windll.kernel32.SetThreadExecutionState
        fn.argtypes = [ctypes.c_uint32]
        fn.restype = ctypes.c_uint32
        return fn(_ES_CONTINUOUS | _ES_SYSTEM_REQUIRED if on else _ES_CONTINUOUS) != 0
    except (AttributeError, OSError):
        return False



def lower_thread_priority(nice, idle_io=False):
    """Baja la prioridad del hilo actual. En Linux `nice` e `ionice` son por hilo,
    así que la interfaz sigue fluida aunque los hilos de trabajo estén al mínimo.
    Los hilos que cree este hilo después (p. ej. los de onnxruntime) la heredan."""
    if sys.platform == "win32":
        return _lower_thread_priority_windows(nice, idle_io)
    tid = threading.get_native_id()
    if nice:
        try:
            os.setpriority(os.PRIO_PROCESS, tid, nice)
        except OSError:
            pass
    if idle_io and _IOPRIO_SYSCALL:
        try:
            libc = ctypes.CDLL(None, use_errno=True)
            libc.syscall(_IOPRIO_SYSCALL, 1, tid, _IOPRIO_CLASS_IDLE << 13)  # IOPRIO_WHO_PROCESS
        except OSError:
            pass


class SleepInhibitor:
    """Evita que la compu se suspenda mientras hay trabajo.

    Se piden tres bloqueos porque cada escritorio escucha uno distinto:
      - GTK (GNOME y portales),
      - org.freedesktop.PowerManagement (xfce4-power-manager),
      - logind "sleep:idle" (cualquier systemd; lo respeta también XFCE).
    Si alguno no existe, se ignora."""

    def __init__(self, app, window, name):
        self.app, self.window, self.name = app, window, name
        self.gtk_cookie = 0
        self.xfce_cookie = None
        self.logind_fd = None
        self.windows = False

    @property
    def active(self):
        return bool(self.windows or self.gtk_cookie or self.xfce_cookie is not None or self.logind_fd is not None)

    def acquire(self, reason):
        if self.active:
            return
        if sys.platform == "win32":
            self.windows = _win_execution_state(True)
            return
        from gi.repository import Gio, GLib, Gtk
        try:
            self.gtk_cookie = self.app.inhibit(
                self.window, Gtk.ApplicationInhibitFlags.SUSPEND | Gtk.ApplicationInhibitFlags.IDLE, reason)
        except Exception:
            self.gtk_cookie = 0
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            res = bus.call_sync("org.freedesktop.PowerManagement", "/org/freedesktop/PowerManagement/Inhibit",
                                "org.freedesktop.PowerManagement.Inhibit", "Inhibit",
                                GLib.Variant("(ss)", (self.name, reason)), GLib.VariantType("(u)"),
                                Gio.DBusCallFlags.NONE, 1500, None)
            self.xfce_cookie = res.unpack()[0]
        except Exception:
            self.xfce_cookie = None
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            res, fds = bus.call_with_unix_fd_list_sync(
                "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "Inhibit",
                GLib.Variant("(ssss)", ("sleep:idle", self.name, reason, "block")), GLib.VariantType("(h)"),
                Gio.DBusCallFlags.NONE, 1500, None, None)
            self.logind_fd = fds.get(res.unpack()[0])  # el bloqueo dura mientras el fd esté abierto
        except Exception:
            self.logind_fd = None

    def release(self):
        if self.windows:
            _win_execution_state(False)
            self.windows = False
        from gi.repository import Gio, GLib
        if self.gtk_cookie:
            try:
                self.app.uninhibit(self.gtk_cookie)
            except Exception:
                pass
            self.gtk_cookie = 0
        if self.xfce_cookie is not None:
            try:
                bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
                bus.call_sync("org.freedesktop.PowerManagement", "/org/freedesktop/PowerManagement/Inhibit",
                              "org.freedesktop.PowerManagement.Inhibit", "UnInhibit",
                              GLib.Variant("(u)", (self.xfce_cookie,)), None, Gio.DBusCallFlags.NONE, 1500, None)
            except Exception:
                pass
            self.xfce_cookie = None
        if self.logind_fd is not None:
            try:
                os.close(self.logind_fd)
            except OSError:
                pass
            self.logind_fd = None

    def describe(self):
        parts = [n for n, on in (("Windows", self.windows), ("GTK", self.gtk_cookie), ("XFCE", self.xfce_cookie is not None),
                                 ("logind", self.logind_fd is not None)) if on]
        return ", ".join(parts) or "ninguno"


# --- rutas -------------------------------------------------------------------------------
_OCULTO_O_DE_SISTEMA = 0x2 | 0x4


def oculto(nombre, st):
    """Si un archivo o carpeta es oculto: empieza con punto o, en Windows, tiene el atributo «oculto»
    o «de sistema» (desktop.ini, Thumbs.db, $RECYCLE.BIN…). `st`: su lstat."""
    return nombre.startswith(".") or bool(getattr(st, "st_file_attributes", 0) & _OCULTO_O_DE_SISTEMA)


def saltear_carpeta(padre, nombre):
    """Carpetas en las que no hay que entrar: ocultas, ilegibles y uniones (junctions) de Windows.
    os.walk entra en las uniones aunque no siga enlaces: la misma foto parecería estar repetida, y
    «la copia de más» sería el único archivo que hay."""
    ruta = os.path.join(padre, nombre)
    try:
        return oculto(nombre, os.lstat(ruta)) or os.path.isjunction(ruta)
    except OSError:
        return True


def ruta_relativa(ruta, base):
    """os.path.relpath, o la ruta completa si están en unidades distintas (en Windows da error)."""
    try:
        return os.path.relpath(ruta, base)
    except ValueError:
        return ruta


# --- papelera ----------------------------------------------------------------------------
def a_la_papelera(ruta):
    """Manda un archivo a la papelera, o lanza un error y lo deja donde está. Nunca lo borra."""
    if sys.platform == "win32":
        _papelera_windows(os.path.abspath(ruta))
    else:
        from gi.repository import Gio
        Gio.File.new_for_path(ruta).trash(None)


def _papelera_windows(ruta):
    """No se usa Gio: en Windows pregunta por cada archivo y, donde no hay papelera de reciclaje
    (pendrives, carpetas de red), Windows borra definitivamente. Acá eso es un error."""
    from ctypes import wintypes as w

    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [("hwnd", w.HWND), ("wFunc", w.UINT), ("pFrom", ctypes.c_void_p), ("pTo", w.LPCWSTR),
                    ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", w.BOOL),
                    ("hNameMappings", w.LPVOID), ("lpszProgressTitle", w.LPCWSTR)]

    unidad = os.path.splitdrive(ruta)[0] + "\\"
    if ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(unidad)) != 3:   # DRIVE_FIXED
        raise OSError(_("la unidad {unidad} no tiene papelera; no se tocó", unidad=unidad))
    # Con rutas más largas que esto (MAX_PATH), Windows no usa la papelera: borra definitivamente.
    if len(ruta.encode("utf-16-le")) // 2 >= 260:
        raise OSError(_("la ruta es demasiado larga para la papelera de Windows; no se tocó"))
    # Borrar con «deshacer» (o sea, a la papelera), en silencio y sin preguntar por cada archivo; pero
    # avisando (WANTNUKEWARNING) si no entra en la papelera y Windows fuera a borrarlo de verdad.
    FO_DELETE, SILENT, NOCONFIRM, ALLOWUNDO, NOERRORUI, NUKEWARNING = 3, 0x4, 0x10, 0x40, 0x400, 0x4000
    lista = ctypes.create_unicode_buffer(ruta, len(ruta) + 2)   # termina en doble cero
    op = SHFILEOPSTRUCTW(None, FO_DELETE, ctypes.addressof(lista), None,
                         SILENT | NOCONFIRM | ALLOWUNDO | NOERRORUI | NUKEWARNING, False, None, None)
    ole32 = ctypes.windll.ole32
    com = ole32.CoInitializeEx(None, 2) >= 0    # el shell de Windows lo pide en cada hilo
    try:
        codigo = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    finally:
        if com:
            ole32.CoUninitialize()
    if codigo or op.fAnyOperationsAborted or os.path.lexists(ruta):
        raise OSError(_("Windows no lo pudo mandar a la papelera (código {codigo})", codigo=codigo))
