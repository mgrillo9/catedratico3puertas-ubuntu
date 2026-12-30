"""Arma la carpeta portable de Windows desde Linux, sin Windows: hace falta Wine (solo para el
compilador y las pruebas), zstd, tar y objdump (binutils).

    python3 -I paquetes.py  DESTINO     baja las librerías (una sola vez)
    python3 armar_en_linux.py DESTINO   arma DESTINO/Catedratico3Puertas
    python3 armar_en_linux.py DESTINO --codigo   solo renueva el código, sobre una carpeta ya armada
    (con --zip, además deja el .zip para publicar al lado del .deb)
    (con --coleccion=CARPETA, suma esas fotos para «El Auto del Día»: versiones de prueba)

De las librerías entra solo lo que se usa: se parte de Python, sus módulos, GTK y los lectores de
imagen, y se siguen las DLL que cada uno pide. OpenCV viene en un solo módulo que exige las DLL de
todas sus partes (3D con VTK y Ogre, ventanas con Qt, video, OCR…): las que la suite no usa se
reemplazan por DLL huecas, con los mismos nombres adentro, que solo avisan si alguien las llama."""

import collections
import concurrent.futures as cf
import glob
import json
import os
import re
import shutil
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
CODIGO = os.path.dirname(AQUI)
DEST = os.path.abspath(sys.argv[1])
SYS = os.path.join(DEST, "msys")                 # todos los paquetes, descomprimidos
RAIZ = os.path.join(SYS, "ucrt64")
OUT = os.path.join(DEST, "Catedratico3Puertas")
RT = os.path.join(OUT, "runtime")
PROGRAMAS = [("Catedratico3Puertas", "catedratico", "ar.mg.Catedratico3Puertas"),
             ("ChauPatente", "chau-patente", "ar.mg.ChauPatente"),
             ("FiltrandoLaVoiture", "filtrando-la-voiture", "ar.mg.FiltrandoLaVoiture"),
             ("LateNola", "late-nola", "ar.mg.LateNola")]
# Partes de OpenCV que usa la suite (cv2.resize, GaussianBlur, Canny, HoughLinesP, fitLine, inpaint…).
OPENCV = {"core", "imgproc", "photo", "geometry", "flann"}
# Módulos de Python que usa la suite (los demás de site-packages no se copian).
MODULOS = ("gi", "cairo", "numpy", "PIL", "cv2")
SIN_PYTHON = {"test", "idlelib", "turtledemo", "ensurepip", "lib2to3", "tkinter", "site-packages", "__pycache__"}
WINE = dict(os.environ, WINEPREFIX=os.path.join(DEST, "prefijo-wine"), WINEDEBUG="-all",
            WINEDLLOVERRIDES="mscoree,mshtml=", LANG="C.UTF-8")


def paso(t):
    print(f"== {t}", flush=True)


def wine(*orden, **kw):
    return subprocess.run(["wine", *orden], env=dict(WINE, **kw.pop("env", {})), capture_output=True, text=True,
                          errors="replace", timeout=300, **kw)


def descomprimir():
    with open(os.path.join(DEST, "paquetes.json")) as f:
        fichas = json.load(f)
    faltan = [os.path.basename(f["url"]).replace("%2B", "+") for f in fichas.values() if f["url"]]
    os.makedirs(SYS, exist_ok=True)

    def uno(nombre):
        marca = os.path.join(SYS, ".hecho-" + nombre)
        if not os.path.exists(marca):
            subprocess.run(["tar", "--zstd", "-xf", os.path.join(DEST, "paquetes", nombre), "-C", SYS,
                            "--exclude=.PKGINFO", "--exclude=.BUILDINFO", "--exclude=.MTREE", "--exclude=.INSTALL",
                            "--exclude=ucrt64/share/doc", "--exclude=ucrt64/share/man", "--exclude=ucrt64/share/gtk-doc"],
                           check=True)
            open(marca, "w").close()
    with cf.ThreadPoolExecutor(6) as ex:
        list(ex.map(uno, faltan))


def pide(ruta):
    """DLL que importa un .exe/.dll/.pyd (también las de carga diferida)."""
    t = subprocess.run(["objdump", "-p", ruta], capture_output=True, text=True, errors="replace").stdout
    return re.findall(r"DLL Name: (\S+)", t)


def copiar(rel, destino=None):
    a, b = os.path.join(RAIZ, rel), os.path.join(RT, destino or rel)
    if os.path.isdir(a):
        shutil.copytree(a, b, dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.a", "*.pyc", "__pycache__", "*.h", "*.pdb"))
    elif os.path.exists(a):
        os.makedirs(os.path.dirname(b), exist_ok=True)
        shutil.copy2(a, b)
    else:
        print("   no está:", rel)


HUECA = """#include <windows.h>
#include <stdlib.h>
__attribute__((aligned(64))) char datos[4096];
void nada(void) {
    MessageBoxW(NULL, L"Falta una parte de OpenCV que esta versi\\u00f3n no incluye.", L"Catedr\\u00e1tico 3 Puertas", MB_ICONERROR);
    abort();
}
"""


def huecas():
    """Arma en DEST/huecas las DLL de OpenCV que no se usan."""
    tmp = os.path.join(DEST, "huecas")
    os.makedirs(tmp, exist_ok=True)
    cv = glob.glob(RAIZ + "/lib/python3.*/site-packages/cv2*.pyd")[0]
    t = subprocess.run(["objdump", "-p", cv], capture_output=True, text=True, errors="replace").stdout
    partes = {}
    for bloque in t.split("DLL Name: ")[1:]:
        dll = bloque.split(None, 1)[0]
        parte = re.fullmatch(r"libopencv_(\w+)-\d+\.dll", dll)
        if parte and parte[1] not in OPENCV:
            tabla = bloque.split("\n\n", 1)[0]
            partes[dll] = re.findall(r"^\s+[0-9a-f]+\s+\S+\s+[0-9a-f]+\s+(\S+)", tabla, re.M)
    with open(tmp + "/hueca.c", "w") as f:
        f.write(HUECA)

    def una(cosa):
        dll, nombres = cosa
        with open(f"{tmp}/{dll}.def", "w") as f:
            f.write(f'LIBRARY "{dll}"\nEXPORTS\n')
            for n in nombres:      # tablas virtuales y tipos son datos; el resto, funciones
                f.write(f'  "{n}" = datos DATA\n' if re.match(r"_ZT[VIST]", n) else f'  "{n}" = nada\n')
        r = wine(RAIZ + "/bin/gcc.exe", "-shared", "-s", "hueca.c", dll + ".def", "-o", dll, cwd=tmp,
                 env={"WINEPATH": "Z:" + (RAIZ + "/bin").replace("/", "\\")})
        if r.returncode:
            sys.exit(f"hueca {dll}: {r.stderr[-800:]}")
        return dll
    with cf.ThreadPoolExecutor(6) as ex:
        return {d.lower(): f"{tmp}/{d}" for d in ex.map(una, partes.items())}


def puente():
    """onnxruntime para Python: la DLL de MSYS2 más el puente propio (MSYS2 no trae el módulo)."""
    r = wine(RAIZ + "/bin/gcc.exe", "-O2", "-s", "-shared", "-I", "Z:" + RAIZ + "/include", AQUI + "/ort_puente.c",
             RAIZ + "/bin/onnxruntime.dll", "-o", RT + "/bin/ort_puente.dll",
             env={"WINEPATH": "Z:" + (RAIZ + "/bin").replace("/", "\\")})
    if r.returncode:
        sys.exit("ort_puente: " + r.stderr[-1500:])
    destino = glob.glob(RT + "/lib/python3.*/site-packages")[0] + "/onnxruntime"
    os.makedirs(destino, exist_ok=True)
    shutil.copy(AQUI + "/ort_windows.py", destino + "/__init__.py")


def runtime(huecas):
    pylib = os.path.basename(glob.glob(RAIZ + "/lib/python3.*")[0])
    for n in sorted(os.listdir(f"{RAIZ}/lib/{pylib}")):
        if n not in SIN_PYTHON:
            copiar(f"lib/{pylib}/{n}")
    sitio = f"lib/{pylib}/site-packages"
    for n in sorted(os.listdir(f"{RAIZ}/{sitio}")):
        if re.split(r"[-.]", n)[0].lower() in {m.lower() for m in MODULOS}:
            copiar(f"{sitio}/{n}")
    for sobra in glob.glob(f"{RT}/{sitio}/numpy/**/tests", recursive=True):
        shutil.rmtree(sobra, ignore_errors=True)
    for rel in ("lib/girepository-1.0", "lib/gdk-pixbuf-2.0", "share/glib-2.0/schemas", "share/gtk-4.0",
                "share/icons/Adwaita", "share/icons/hicolor/index.theme", "share/locale/es", "etc/fonts", "share/licenses",
                "share/fontconfig", "share/mime"):
        copiar(rel)

    disponibles = {n.lower(): n for n in os.listdir(RAIZ + "/bin") if n.lower().endswith(".dll")}
    cola = ["python.exe", "pythonw.exe", "gspawn-win64-helper.exe",
            "gspawn-win64-helper-console.exe", "onnxruntime.dll"]
    # Las que pide PyGObject por nombre, según los .typelib
    for t in ("Gtk-4.0", "Gdk-4.0", "Gsk-4.0", "GdkPixbuf-2.0", "Gio-2.0", "GLib-2.0", "GObject-2.0", "GModule-2.0",
              "Pango-1.0", "PangoCairo-1.0", "PangoFT2-1.0", "HarfBuzz-0.0", "Graphene-1.0", "cairo-1.0", "GdkWin32-4.0"):
        try:
            with open(f"{RAIZ}/lib/girepository-1.0/{t}.typelib", "rb") as f:
                cola += [d.decode() for d in re.findall(rb"lib[\w.+-]+?\.dll", f.read())]
        except FileNotFoundError:
            print("   sin typelib", t)
    modulos = [os.path.join(c, f) for c, _d, fs in os.walk(RT + "/lib") for f in fs if f.lower().endswith((".pyd", ".dll"))]
    os.makedirs(RT + "/bin", exist_ok=True)
    copiadas, faltan = set(), collections.defaultdict(list)
    with cf.ThreadPoolExecutor(8) as ex:
        for ruta, dlls in zip(modulos, ex.map(pide, modulos)):
            for d in dlls:
                (cola.append(d) if d.lower() in disponibles else faltan[d].append(os.path.basename(ruta)))
        while cola:
            tanda = sorted({disponibles.get(n.lower(), n) for n in cola} - copiadas)
            tanda = [n for n in tanda if os.path.exists(f"{RAIZ}/bin/{n}")]
            copiadas |= set(tanda)
            origen = {n: huecas.get(n.lower(), f"{RAIZ}/bin/{n}") for n in tanda}
            for n, de in origen.items():
                shutil.copy2(de, f"{RT}/bin/{n}")
            cola = []
            for n, dlls in zip(tanda, ex.map(pide, origen.values())):
                for d in dlls:
                    (cola.append(d) if d.lower() in disponibles else faltan[d].append(n))
    windows = {n.lower() for n in os.listdir(WINE["WINEPREFIX"] + "/drive_c/windows/system32")}
    propias = {os.path.basename(m).lower() for m in modulos}
    falta = {d: q[:3] for d, q in faltan.items() if d.lower() not in windows | propias and not d.lower().startswith(("api-ms-", "ext-ms-"))}
    print(f"   {len(copiadas)} archivos en bin; DLL que no están ni en Windows (Wine) ni en los paquetes: {falta or 'ninguna'}")


def suite():
    iconos = RT + "/share/icons/hicolor/scalable/apps"
    os.makedirs(iconos, exist_ok=True)
    for f in glob.glob(CODIGO + "/packaging/*.svg"):
        shutil.copy(f, iconos)
    for d in ("app", "modelos", "datos"):
        os.makedirs(f"{OUT}/{d}", exist_ok=True)
    for m in ("catedratico", "chaupatente", "filtrandolavoiture", "latenola"):
        os.makedirs(f"{OUT}/app/{m}", exist_ok=True)
        for f in glob.glob(f"{CODIGO}/{m}/*.py"):
            shutil.copy(f, f"{OUT}/app/{m}/")
    for f in ("fondo.jpg", "estilo.css"):
        shutil.copy(f"{CODIGO}/catedratico/{f}", OUT + "/app/catedratico/")
    shutil.copytree(CODIGO + "/catedratico/letras", OUT + "/app/catedratico/letras", dirs_exist_ok=True)
    shutil.rmtree(OUT + "/app/catedratico/fotos", ignore_errors=True)
    shutil.copytree(CODIGO + "/catedratico/fotos", OUT + "/app/catedratico/fotos")
    for a in sys.argv:
        if a.startswith("--coleccion="):
            shutil.copytree(a.split("=", 1)[1], OUT + "/app/catedratico/fotos/coleccion", ignore=shutil.ignore_patterns("*.json"), dirs_exist_ok=True)
    for f in ("winstart.py", "probar_runtime.py"):
        shutil.copy(f"{AQUI}/{f}", OUT + "/app/")
    for f in ("plates.onnx", "lama.onnx", "clip-vision.onnx", "textos.npz"):
        shutil.copy(f"{CODIGO}/modelos/{f}", OUT + "/modelos/")
    shutil.copy(CODIGO + "/LICENCIAS.txt", OUT)
    shutil.copy(CODIGO + "/LICENSE", OUT + "/LICENSE.txt")
    for f in os.listdir(AQUI + "/plantillas"):      # fin de línea de Windows, para cmd.exe y el Bloc de notas
        with open(f"{AQUI}/plantillas/{f}", encoding="utf-8") as e, \
             open(f"{OUT}/{f}", "w", encoding="utf-8", newline="\r\n") as s:
            s.write(e.read())


def generar():
    subprocess.run(["glib-compile-schemas", RT + "/share/glib-2.0/schemas"], check=True, capture_output=True)
    for tema in ("hicolor", "Adwaita"):
        r = subprocess.run(["gtk4-update-icon-cache", "-q", "-f", "-t", f"{RT}/share/icons/{tema}"], capture_output=True)
        if r.returncode:
            print(f"   aviso: sin caché de íconos {tema} (no hace falta para andar)")
    # gdk-pixbuf-query-loaders falla si la ruta tiene acentos (C:\\Users\\Martín): se corre acá, y la lista
    # queda con rutas relativas, que gdk-pixbuf completa con la carpeta donde esté runtime.
    lectores = glob.glob(RT + "/lib/gdk-pixbuf-2.0/*/loaders")[0]
    r = wine(RAIZ + "/bin/gdk-pixbuf-query-loaders.exe", env={"GDK_PIXBUF_MODULEDIR": "Z:" + lectores})
    lista = re.sub(r'^"[^"]*?(lib[\\/]+gdk-pixbuf-2\.0[^"]*)"', lambda m: '"' + re.sub(r"[\\/]+", r"\\\\", m[1]) + '"',
                   r.stdout.replace("\r", ""), flags=re.M)
    hay = re.findall(r'^"(lib\\\\.+?)"', lista, re.M)
    if len(hay) != len(glob.glob(lectores + "/*.dll")):
        sys.exit(f"lectores de imagen: {len(hay)} en la lista; {r.stderr[-600:]}")
    with open(lectores + ".cache", "w", encoding="utf-8", newline="\n") as f:
        f.write(re.sub(r"^# (LoaderDir|Automatically|Created).*\n", "", lista, flags=re.M))
    print(f"   {len(hay)} lectores de imagen")
    r = wine(RT + "/bin/python.exe", "-m", "compileall", "-q", "-j", "4", "--invalidation-mode", "unchecked-hash", "lib",
             cwd=RT, env={"PYTHONHOME": "Z:" + RT})   # ruta relativa: que no viaje la de esta compu
    print("   bytecode:", "listo" if r.returncode == 0 else "incompleto (solo demora el primer arranque)")


def lanzadores():
    tmp = os.path.join(DEST, "exe")
    os.makedirs(tmp, exist_ok=True)
    entorno = {"WINEPATH": "Z:" + (RAIZ + "/bin").replace("/", "\\")}

    def uno(datos):
        exe, programa, icono = datos
        subprocess.run([sys.executable, AQUI + "/icono.py", f"{CODIGO}/packaging/{icono}.svg", f"{tmp}/{exe}.ico"], check=True)
        with open(f"{tmp}/{exe}.rc", "w") as f:
            f.write(f'1 ICON "{exe}.ico"\n')
        r = wine(RAIZ + "/bin/windres.exe", f"{exe}.rc", "-O", "coff", "-o", f"{exe}.res.o", cwd=tmp, env=entorno)
        if r.returncode:
            sys.exit(f"windres {exe}: {r.stderr[-800:]}")
        with open(f"{tmp}/{exe}.c", "w", encoding="utf-8") as f:
            f.write(f'#define PROGRAMA L"{programa}"\n#include "lanzador.c"\n')
        r = wine(RAIZ + "/bin/gcc.exe", "-O2", "-static", "-mwindows", "-municode", f"{exe}.c", f"{exe}.res.o", "-o",
                 f"{exe}.exe", cwd=tmp, env=entorno)
        if r.returncode:
            sys.exit(f"gcc {exe}: {r.stderr[-800:]}")
        shutil.copy(f"{tmp}/{exe}.exe", OUT)
        return exe

    shutil.copy(AQUI + "/lanzador.c", tmp)
    with cf.ThreadPoolExecutor(4) as ex:
        print("   " + ", ".join(ex.map(uno, PROGRAMAS)))


def comprimir():
    version = re.search(r'VERSION = "(.+?)"', open(CODIGO + "/catedratico/__init__.py", encoding="utf-8").read())[1]
    shutil.rmtree(OUT + "/datos", ignore_errors=True)      # los ajustes de las pruebas no se publican
    os.makedirs(OUT + "/datos")
    destino = os.path.join(os.path.dirname(CODIGO), f"catedratico-3-puertas_{version}_windows.zip")
    if os.path.exists(destino):
        os.remove(destino)
    subprocess.run(["7z", "a", "-tzip", "-mx=3", "-bso0", "-bsp0", destino, "Catedratico3Puertas"], cwd=DEST, check=True)
    print(f"{destino}  ({os.path.getsize(destino) / 1e6:.0f} MB)")


def main():
    if "--codigo" in sys.argv:
        suite()
        return comprimir() if "--zip" in sys.argv else None
    paso("descomprimir los paquetes")
    descomprimir()
    if not os.path.isdir(WINE["WINEPREFIX"]):
        paso("crear un Windows de prueba (Wine) aparte")
        subprocess.run(["wineboot", "-i"], env=WINE, capture_output=True, timeout=300)
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    paso("DLL huecas para lo que OpenCV exige y no se usa")
    reemplazos = huecas()
    print(f"   {len(reemplazos)}")
    paso("copiar solo lo que se usa")
    runtime(reemplazos)
    paso("onnxruntime")
    puente()
    paso("poner la suite")
    suite()
    paso("esquemas, íconos y bytecode")
    generar()
    paso("compilar los .exe")
    lanzadores()
    print(subprocess.run(["du", "-sh", OUT], capture_output=True, text=True).stdout.strip())
    if "--zip" in sys.argv:
        paso("comprimir")
        comprimir()


if __name__ == "__main__":
    main()
