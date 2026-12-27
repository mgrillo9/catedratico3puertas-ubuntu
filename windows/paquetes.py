"""Consigue los paquetes de Windows (MSYS2, UCRT64) sin tener Windows: lee las fichas públicas de
packages.msys2.org, resuelve las dependencias, baja cada paquete y comprueba su SHA-256.

    python3 -I paquetes.py CARPETA            baja lo que falte a CARPETA/paquetes
    python3 -I paquetes.py CARPETA --calcular  solo dice cuánto hay que bajar"""

import hashlib
import html
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

PREF = "mingw-w64-ucrt-x86_64-"
RAICES = ("python python-gobject python-cairo gtk4 python-numpy python-pillow python-opencv onnxruntime "
          "libheif libde265 gdk-pixbuf2 webp-pixbuf-loader librsvg adwaita-icon-theme").split()
COMPILADOR = ["gcc"]            # solo para armar los .exe; no va en la carpeta portable
# Los arrastra OpenCV para funciones (ventanas, 3D) que la suite no usa: el módulo de Python no los
# necesita para cargar (lo comprueba armar_en_linux.py al revisar las DLL).
SOBRAN = ("qt6", "ogre3d", "bullet", "vtk", "viskores")
VIRTUALES = {"fc-libs": "libgfortran", "omp": "libgomp", "libsharpyuv": "libwebp", "libjpeg": "libjpeg-turbo", "sdl2": "sdl2-compat", "vulkan": "vulkan-loader"}
# El onnxruntime 1.29.0-2 del repositorio quedó compilado contra abseil 20260526, y el repositorio ya
# va por otra versión (diciembre de 2026): sin estas compañeras no carga. Los SHA-256 se anotaron después
# de comprobar la firma GPG de MSYS2 (5F944B02…A0AA7F57). Cuando MSYS2 recompile onnxruntime, vaciar esto.
ANTERIORES = {
    "abseil-cpp": ("20260526.0-1", "89803dbb88b7e1a18169fd2ecefa2b85de3d99fcd5d6899b737e4451532b691f"),
    "protobuf": ("36.2-1", "39446eb547ad14187dc6f126ea978ec49c9648db340e14c244da033a030502eb"),
    "onnx": ("1.21.0-5", "ea80d4cf93cdfd7426f97f61576112ec8b442e8af62e40c7e30f503dbd532a2e"),
    "re2": ("20251105-3", "42b02745d0725a58a0bd442ebc7bf82b28b42257e28c5459bd02ee80b2a2fa92"),
}


def _leer(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "generic-client"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(pedido, timeout=60) as r:
                return r.read()
        except OSError:
            if intento == 2:
                raise


def _ficha(nombre):
    t = _leer(f"https://packages.msys2.org/packages/{PREF}{nombre}").decode()

    def campo(c):
        m = re.search(rf"<dt[^>]*>\s*{re.escape(c)}\s*</dt>\s*(.*?)(?=<dt|</dl>)", t, re.S)
        return m.group(1) if m else ""

    def limpio(s):
        return html.unescape(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", s))).strip()

    url = re.search(r"https://mirror\.msys2\.org/mingw/ucrt64/[^\"<\s]+?\.pkg\.tar\.zst", t)
    deps = re.findall(rf"packages/{re.escape(PREF)}([^\"?#/]+)", campo("Dependencies:"))
    return nombre, {"deps": sorted({html.unescape(d) for d in deps}), "url": html.unescape(url.group(0)) if url else None,
                    "sha": limpio(campo("SHA256:")), "peso": limpio(campo("Package Size:")), "ver": limpio(campo("Version:"))}


def _mb(s):
    m = re.match(r"([\d.]+)\s*(\w+)", s or "")
    return float(m[1]) * {"B": 1e-6, "KB": 1e-3, "MB": 1, "GB": 1000}[m[2]] if m else 0


def resolver(raices):
    fichas, cola = {}, list(raices)
    with ThreadPoolExecutor(6) as ex:
        while cola:
            nuevas = dict(ex.map(_ficha, cola))
            fichas.update(nuevas)
            deps = {VIRTUALES.get(d, d) for f in nuevas.values() for d in f["deps"]}
            cola = sorted(d for d in deps - set(fichas) if not d.startswith(SOBRAN))
    for n, (version, sha) in ANTERIORES.items():
        if n in fichas:
            fichas[n].update(ver=version, sha=sha,
                             url=f"https://mirror.msys2.org/mingw/ucrt64/{PREF}{n}-{version}-any.pkg.tar.zst")
    return fichas


def bajar(carpeta, nombre, ficha):
    destino = os.path.join(carpeta, os.path.basename(ficha["url"]).replace("%2B", "+"))
    if not os.path.exists(destino):
        datos = _leer(ficha["url"])
        if hashlib.sha256(datos).hexdigest() != ficha["sha"]:
            raise RuntimeError(f"{nombre}: el SHA-256 no coincide con el publicado; no se guarda")
        with open(destino + ".parte", "wb") as f:
            f.write(datos)
        os.replace(destino + ".parte", destino)
    return nombre, destino


def main():
    base = sys.argv[1]
    lista = os.path.join(base, "paquetes.json")
    if os.path.exists(lista):
        with open(lista) as f:
            fichas = json.load(f)
    else:
        fichas = resolver(RAICES + COMPILADOR)
        with open(lista, "w") as f:
            json.dump(fichas, f, indent=1)
    reales = {n: f for n, f in fichas.items() if f["url"]}
    print(f"{len(reales)} paquetes, {sum(_mb(f['peso']) for f in reales.values()):.0f} MB."
          f" Sin paquete propio: {sorted(set(fichas) - set(reales))}", flush=True)
    if "--calcular" in sys.argv:
        return
    os.makedirs(os.path.join(base, "paquetes"), exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        hechos = dict(ex.map(lambda nf: bajar(os.path.join(base, "paquetes"), *nf), reales.items()))
    print(f"listos y verificados: {len(hechos)}")


if __name__ == "__main__":
    main()
