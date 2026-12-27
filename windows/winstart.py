"""Arranque de «Catedrático 3 Puertas» portable para Windows.

Lo ejecutan los .exe de la carpeta (a través de pythonw.exe) o, para usar la terminal,
consola.cmd. Prepara el entorno (rutas de GTK, modelos, ajustes), deja un registro de
errores en datos\\registro.txt y abre el programa que se pidió:

    winstart.py chau-patente [opciones]       winstart.py catedratico
    winstart.py filtrando-la-voiture          winstart.py late-nola
    winstart.py --probar [foto.heic]          revisa que todo esté en su lugar
"""

import glob
import os
import sys
import time
import traceback

PROGRAMAS = {
    "catedratico": "catedratico", "catedratico-3-puertas": "catedratico",
    "chau-patente": "chaupatente", "chaupatente": "chaupatente",
    "filtrando-la-voiture": "filtrandolavoiture", "filtrandolavoiture": "filtrandolavoiture",
    "late-nola": "latenola", "latenola": "latenola",
}
TITULO = "Catedrático 3 Puertas"
AQUI = os.path.dirname(os.path.abspath(__file__))   # …\app
BASE = os.path.dirname(AQUI)                         # la carpeta portable
RUNTIME = os.path.join(BASE, "runtime")


def _escribible(carpeta):
    try:
        os.makedirs(carpeta, exist_ok=True)
        prueba = os.path.join(carpeta, ".prueba")
        with open(prueba, "w") as f:
            f.write("x")
        os.remove(prueba)
        return True
    except OSError:
        return False


def carpeta_datos():
    """Los ajustes viajan con la carpeta; si está en un lugar de solo lectura, van al perfil."""
    datos = os.path.join(BASE, "datos")
    if _escribible(datos):
        return datos
    alterna = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Catedratico3Puertas")
    os.makedirs(alterna, exist_ok=True)
    return alterna


def abrir_registro(datos):
    """Con pythonw.exe no hay terminal: lo que se imprima (y los avisos de GTK) va a un archivo."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    ruta = os.path.join(datos, "registro.txt")
    try:
        if os.path.getsize(ruta) > 1_000_000:
            os.remove(ruta)
    except OSError:
        pass
    try:
        log = open(ruta, "a", encoding="utf-8", buffering=1)
    except OSError:
        return
    log.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')}  {' '.join(sys.argv)}\n")
    sys.stdout = sys.stdout or log
    sys.stderr = sys.stderr or log
    try:  # los avisos de las librerías en C escriben directo al descriptor 2
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
    except OSError:
        pass


def preparar_entorno():
    datos = carpeta_datos()
    abrir_registro(datos)
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass
    env = os.environ
    binarios = os.path.join(RUNTIME, "bin")
    env["PATH"] = binarios + os.pathsep + env.get("PATH", "")
    if hasattr(os, "add_dll_directory") and os.path.isdir(binarios):
        os.add_dll_directory(binarios)
    modelos = os.path.join(BASE, "modelos")
    env["XDG_CONFIG_HOME"] = datos                      # los ajustes de cada programa
    env["XDG_CACHE_HOME"] = os.path.join(datos, "cache")
    env["CATEDRATICO_MODELOS"] = modelos
    env["CHAU_PATENTE_MODELO"] = os.path.join(modelos, "plates.onnx")
    env["CHAU_PATENTE_LAMA"] = os.path.join(modelos, "lama.onnx")
    # Solo se apunta a lo que existe: una carpeta incompleta no debe romper a GTK de formas raras.
    for variable, ruta in (("GI_TYPELIB_PATH", os.path.join(RUNTIME, "lib", "girepository-1.0")),
                           ("GSETTINGS_SCHEMA_DIR", os.path.join(RUNTIME, "share", "glib-2.0", "schemas")),
                           ("XDG_DATA_DIRS", os.path.join(RUNTIME, "share")),
                           ("FONTCONFIG_PATH", os.path.join(RUNTIME, "etc", "fonts"))):
        if os.path.isdir(ruta):
            env[variable] = ruta
    fuentes = os.path.join(RUNTIME, "etc", "fonts", "fonts.conf")
    if os.path.isfile(fuentes):
        env["FONTCONFIG_FILE"] = fuentes
    env.setdefault("GSK_RENDERER", "cairo")            # no depende del driver de video
    # Lectores de imagen (JPEG, WebP, HEIC, SVG…): la lista viene hecha, con rutas relativas a runtime.
    for lista in glob.glob(os.path.join(glob.escape(RUNTIME), "lib", "gdk-pixbuf-2.0", "*", "loaders.cache")):
        env["GDK_PIXBUF_MODULE_FILE"] = lista
    env["PYTHONNOUSERSITE"] = "1"
    return datos


def avisar_error(texto):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, texto[:1800], TITULO, 0x10)
    except Exception:
        pass


DATOS = None


def main(argv):
    global DATOS
    pedido = argv[1].lower() if len(argv) > 1 else "catedratico"
    try:
        DATOS = preparar_entorno()
        if AQUI not in sys.path:
            sys.path.insert(0, AQUI)
        if pedido == "--probar":
            import probar_runtime
            return probar_runtime.main(argv[2:])
        modulo = PROGRAMAS.get(pedido)
        if modulo is None:
            avisar_error(f"No conozco el programa «{pedido}». Los que hay: " + ", ".join(sorted(set(PROGRAMAS))))
            return 2
        sys.argv = [pedido] + argv[2:]
        import importlib
        return importlib.import_module(modulo + ".app").main()
    except SystemExit:
        raise
    except BaseException:
        detalle = traceback.format_exc()
        print(detalle, file=sys.stderr)
        avisar_error(f"{TITULO} no pudo arrancar / could not start.\n\nEl detalle quedó en / Details in:\n"
                     f"{os.path.join(DATOS or os.path.join(BASE, 'datos'), 'registro.txt')}\n\n"
                     f"{detalle.strip().splitlines()[-1]}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
