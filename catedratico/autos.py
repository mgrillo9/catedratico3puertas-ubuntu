"""Las fotos de autos de la portada y de «El Auto del Día».

Unas pocas viajan con la suite (fotos/): son las que aparecen al azar en la portada, sin
internet. El botón «El Auto del Día» trae otra de la carpeta pública `FOTOS` (programas.py),
y solo se conecta cuando se lo toca. Si no hay conexión, muestra una de las incluidas.
Las versiones de prueba traen además fotos/coleccion/, para el botón (ver LEEME.md).

La carpeta pública tiene un `lista.json` (["0001.jpg", "0002.jpg", …]) y las fotos al lado."""

import glob
import json
import os
import random
import re
import urllib.request

from . import VERSION
from .programas import FOTOS

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fotos")
NOMBRE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\.jpg")    # nada de rutas ni direcciones de otro lado
ESPERA = 15                                                # segundos
MAX_LISTA, MAX_FOTO = 2_000_000, 8_000_000                 # bytes
_lista = []                                                # se baja una vez por sesión


def incluidas():
    return sorted(glob.glob(os.path.join(glob.escape(CARPETA), "*.jpg")))


def coleccion():
    """Las que puede mostrar el botón sin conectarse."""
    return incluidas() + sorted(glob.glob(os.path.join(glob.escape(CARPETA), "coleccion", "*.jpg")))


def al_azar(cuantas):
    todas = incluidas()
    return random.sample(todas, min(cuantas, len(todas)))


def _otra(opciones, anterior):
    """Una al azar que no sea la que se acaba de ver."""
    return random.choice([o for o in opciones if o != anterior] or opciones)


def _bajar(nombre, maximo):
    base = FOTOS.rstrip("/") + "/"
    pedido = urllib.request.Request(base + nombre, headers={"User-Agent": f"Catedratico3Puertas/{VERSION}"})
    with urllib.request.urlopen(pedido, timeout=ESPERA) as r:
        if not r.geturl().startswith(base):
            raise ValueError("la carpeta de fotos llevó a otra dirección")
        datos = r.read(maximo + 1)
    if len(datos) > maximo:
        raise ValueError(f"{nombre} es demasiado grande")
    return datos


def del_dia(anterior=None):
    """(foto en bytes, cuál es, si faltó la conexión). Tarda: llamarla desde un hilo aparte."""
    sin_conexion = False
    if FOTOS:
        try:
            if not _lista:
                nombres = json.loads(_bajar("lista.json", MAX_LISTA))
                _lista[:] = [n for n in nombres if isinstance(n, str) and NOMBRE.fullmatch(n)]
            nombre = _otra(_lista, anterior)
            return _bajar(nombre, MAX_FOTO), nombre, False
        except (OSError, ValueError, LookupError, TypeError) as ex:   # sin internet, o la carpeta no responde
            print(f"El Auto del Día: {type(ex).__name__}: {ex}")
            sin_conexion = True
    ruta = _otra(coleccion(), anterior)
    with open(ruta, "rb") as f:
        return f.read(), ruta, sin_conexion
