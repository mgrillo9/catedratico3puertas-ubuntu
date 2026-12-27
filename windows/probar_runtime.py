"""Autodiagnóstico de la versión portable: revisa, paso por paso, que todo funcione.

    probar.cmd                    revisa todo con una foto sintética
    probar.cmd C:\\fotos\\IMG.HEIC  además abre y procesa esa foto (para comprobar el HEIC)

Termina con código 0 si todo está en orden y 1 si algo falló."""

import os
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
fallos, avisos = [], []


def paso(nombre, funcion):
    print(f"  {nombre:<34}", end="", flush=True)
    try:
        resultado = funcion()
        print(f"OK  {resultado}" if resultado else "OK")
    except Exception as ex:
        fallos.append(nombre)
        print(f"FALLÓ  {type(ex).__name__}: {ex}")


def _gtk():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gdk", "4.0")
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import Gtk
    if not Gtk.init_check():
        raise RuntimeError("GTK no pudo abrir una pantalla")
    return f"GTK {Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}"


def _iconos():
    from gi.repository import Gdk, Gtk
    tema = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
    faltan = [i for i in ("ar.mg.Catedratico3Puertas", "ar.mg.ChauPatente", "ar.mg.FiltrandoLaVoiture",
                          "ar.mg.LateNola") if not tema.has_icon(i)]
    if faltan:
        raise RuntimeError("faltan los íconos " + ", ".join(faltan))
    return "los 4 programas"


def _formatos():
    from gi.repository import GdkPixbuf
    formatos = GdkPixbuf.Pixbuf.get_formats()
    nombres = {f.get_name() for f in formatos}
    mimes = {m for f in formatos for m in f.get_mime_types()}
    faltan = [n for n in ("jpeg", "png", "webp", "svg") if n not in nombres]
    if faltan:
        raise RuntimeError("faltan lectores de imagen: " + ", ".join(faltan))
    if "image/heic" not in mimes:
        avisos.append("No está el lector HEIC: las fotos del iPhone no se van a abrir.")
        return "jpeg, png, webp, svg (SIN HEIC)"
    return "jpeg, png, webp, svg, heic"


def _foto_sintetica(ancho, alto, semilla):
    """Una imagen parecida a una foto: degradados con un poco de grano. (El ruido puro no se
    comprime y desborda el búfer de JPEG de Pillow: no sirve de prueba.)"""
    import numpy as np
    from PIL import Image
    x = np.linspace(0, 255, ancho, dtype=np.float32)[None, :]
    y = np.linspace(255, 0, alto, dtype=np.float32)[:, None]
    rgb = np.stack([x + 0 * y, y + 0 * x, (x + y) / 2], axis=2)
    rgb += np.random.default_rng(semilla).normal(0, 4, rgb.shape)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))


def _librerias():
    import cv2
    import numpy
    import onnxruntime
    import PIL
    cv2.GaussianBlur(numpy.zeros((32, 32, 3), numpy.uint8), (3, 3), 0)
    return (f"numpy {numpy.__version__}, opencv {cv2.__version__}, "
            f"onnxruntime {onnxruntime.__version__}, Pillow {PIL.__version__}")


def _modelos():
    carpeta = os.environ["CATEDRATICO_MODELOS"]
    faltan = [n for n in ("plates.onnx", "lama.onnx", "clip-vision.onnx", "textos.npz")
              if not os.path.isfile(os.path.join(carpeta, n))]
    if faltan:
        raise RuntimeError("faltan en la carpeta modelos: " + ", ".join(faltan))
    return "4 archivos"


def _equipo():
    from catedratico import equipo
    e = equipo.actual()
    if not e.hilos or not e.ram_gb:
        raise RuntimeError(f"escaneo incompleto: {e}")
    p = equipo.perfiles_relleno(e)["Normal"]
    return (f"{e.cpu or 'procesador sin nombre'}, {e.nucleos} núcleos ({e.lentos} de bajo consumo), {e.hilos} hilos, "
            f"{e.ram_gb:.0f} GB; normal = {p['workers']}x{p['threads']}")


def _ventana():
    """Abre la ventana de verdad y pasa por la portada y los tres programas, en los dos idiomas."""
    from gi.repository import Gio, GLib

    from catedratico import idioma, ventana
    from catedratico.programas import PROGRAMAS
    contexto = GLib.MainContext.default()

    def esperar(segundos):
        fin = time.time() + segundos
        while time.time() < fin:
            while contexto.pending():
                contexto.iteration(False)
            time.sleep(0.01)

    antes, guardar = idioma.actual(), idioma.fijar
    app = ventana.Suite(ventana.PORTADA)
    app.set_flags(Gio.ApplicationFlags.NON_UNIQUE)
    app.register(None)
    app.activate()
    esperar(1)
    win = app.get_windows()[0]
    try:
        for codigo in ("es", "en"):
            guardar(codigo)
            win._retraducir()
            for clave in [p.clave for p in PROGRAMAS] + [ventana.PORTADA]:
                if not win.ir(clave):
                    raise RuntimeError(f"no abrió {clave}")
                esperar(0.4)
        ancho, alto = win.get_width(), win.get_height()
    finally:
        guardar(antes)
        win.close()
        esperar(0.3)
    if not ancho or not alto:
        raise RuntimeError("la ventana no se llegó a dibujar")
    return f"portada y 3 programas, en español e inglés ({ancho}x{alto})"


def _cuidado_de_archivos():
    """Los casos de Windows en los que se podría perder un archivo o trabarse un programa."""
    import ctypes

    from catedratico import sistema
    from chaupatente import trabajo as chau
    from filtrandolavoiture import trabajo as filtro
    from latenola import buscar

    def exigir(condicion, que):
        if not condicion:
            raise RuntimeError(que)

    with tempfile.TemporaryDirectory() as t:
        real, union = os.path.join(t, "real"), os.path.join(t, "union")
        os.makedirs(real)
        for ruta in (os.path.join(real, "única 日本.jpg"), os.path.join(real, "desktop.ini"), os.path.join(t, "desktop.ini")):
            with open(ruta, "wb") as f:
                f.write(b"x")
            if ruta.endswith(".ini"):
                ctypes.windll.kernel32.SetFileAttributesW(ruta, 0x2 | 0x4)
        subprocess.run(["cmd", "/c", "mklink", "/J", union, real], capture_output=True, check=True)
        try:
            exigir(buscar.scan(t) == ([], 1), "Late, Nola toma como copias archivos ocultos o de una unión de carpetas")
            exigir(len(filtro.scan(t, True)[0]) == 1, "Filtrando La Voiture entra en las uniones de carpetas")
            exigir(len(chau.find_images([t], True)) == 1, "Chau Patente entra en las uniones de carpetas")
        finally:
            os.rmdir(union)
        larga = os.path.join(t, *["x" * 60] * 5)
        os.makedirs("\\\\?\\" + larga)
        archivo = os.path.join(larga, "prueba.txt")
        with open("\\\\?\\" + archivo, "wb") as f:
            f.write(b"x")
        try:
            sistema.a_la_papelera(archivo)
        except OSError:
            pass
        exigir(os.path.exists("\\\\?\\" + archivo), "una ruta larga se borró en vez de ir a la papelera")
        os.remove("\\\\?\\" + archivo)
        for _i in range(5):
            os.rmdir("\\\\?\\" + larga)
            larga = os.path.dirname(larga)
        for clase, campo in ((buscar.Settings, "last_folder"), (filtro.Settings, "last_src")):
            antes, clase.PATH = clase.PATH, os.path.join(t, "ajustes.json")
            try:
                s = clase()
                setattr(s, campo, "C:\\日本 😀")
                s.save()
                exigir(getattr(clase.load(), campo) == "C:\\日本 😀", "no se guardan carpetas con otros alfabetos")
            finally:
                clase.PATH = antes
    exigir(sistema.ruta_relativa("X:\\a", "C:\\b") == "X:\\a", "falla con carpetas de otra unidad")
    return "uniones, ocultos, rutas largas y otros alfabetos"


def _velocidad():
    import numpy as np

    from chaupatente import core, inpaint
    detector = core.PlateDetector(threads=1, spin=False)
    foto = _foto_sintetica(640, 480, 1)
    t = time.time()
    detector.detect(foto)
    t_detector = time.time() - t
    lama = inpaint.Lama(threads=1, spin=False)
    recorte = np.zeros((512, 512, 3), np.uint8)
    mascara = np.zeros((512, 512), bool)
    mascara[200:260, 180:330] = True
    lama(recorte, mascara)                      # la primera vez calienta
    t = time.time()
    lama(recorte, mascara)
    t_lama = time.time() - t
    return (f"detector {t_detector:.2f} s; relleno LaMa {t_lama:.1f} s con 1 hilo "
            "(referencia: 4,6 s en un núcleo rápido de una i7-13620H con Linux)")


def _de_punta_a_punta(heic):
    entorno = dict(os.environ, PYTHONUTF8="1")
    with tempfile.TemporaryDirectory() as t:
        fotos = []
        jpg = os.path.join(t, "prueba.jpg")
        _foto_sintetica(800, 600, 2).save(jpg, quality=90)
        fotos.append(jpg)
        if heic:
            fotos.append(heic)
        salida = os.path.join(t, "salida")
        winstart = os.path.join(AQUI, "winstart.py")
        r = subprocess.run([sys.executable, winstart, "chau-patente", "--auto", "--salida", salida, *fotos],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno, timeout=900)
        hechas = os.listdir(salida) if os.path.isdir(salida) else []
        if r.returncode != 0 or len(hechas) < len(fotos):
            raise RuntimeError(f"Chau Patente: código {r.returncode}, salieron {len(hechas)} de {len(fotos)}. "
                               + (r.stderr or r.stdout)[-400:])
        carpeta = os.path.join(t, "fotos")
        os.makedirs(carpeta)
        for f in fotos:
            with open(f, "rb") as origen, open(os.path.join(carpeta, os.path.basename(f)), "wb") as destino:
                destino.write(origen.read())
        r = subprocess.run([sys.executable, winstart, "filtrando-la-voiture", "--listar", carpeta],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"Filtrando La Voiture: código {r.returncode}. " + (r.stderr or r.stdout)[-400:])
    return "Chau Patente y Filtrando La Voiture procesaron las fotos" + (" (incluida la HEIC)" if heic else "")


def main(args):
    heic = args[0] if args else None
    if heic and not os.path.isfile(heic):
        print(f"No encuentro la foto {heic}")
        return 2
    print(f"Revisando {os.path.dirname(AQUI)}\n")
    paso("Python", lambda: sys.version.split()[0] + " en " + sys.platform)
    paso("GTK 4", _gtk)
    paso("Íconos", _iconos)
    paso("Lectores de imagen", _formatos)
    paso("Librerías de cálculo", _librerias)
    paso("Modelos", _modelos)
    paso("Escaneo del equipo", _equipo)
    paso("La ventana y sus programas", _ventana)
    paso("Cuidado de los archivos", _cuidado_de_archivos)
    paso("Velocidad de la IA", _velocidad)
    if heic:
        def abrir():
            from chaupatente import core
            im = core.load_image(heic)
            exif = core.heif_exif(heic)
            return f"{im.width}x{im.height}, " + ("con datos de cámara" if exif else "sin datos de cámara")
        paso("Abrir la foto HEIC", abrir)
    paso("Procesar fotos de punta a punta", lambda: _de_punta_a_punta(heic))
    print()
    for aviso in avisos:
        print("AVISO:", aviso)
    if fallos:
        print("FALLÓ: " + ", ".join(fallos))
        print("Mandá esta salida y el archivo datos\\registro.txt para revisarlo.")
        return 1
    print("Todo en orden." + ("" if heic else " Para comprobar el HEIC: probar.cmd C:\\ruta\\foto.heic"))
    return 0
