"""Convierte un .svg en .ico (de 16 a 256 px) para el .exe de cada programa.

    python icono.py entrada.svg salida.ico

Corre con el Python de MSYS2 (el de la terminal UCRT64), que ya tiene GdkPixbuf y Pillow."""

import io
import sys

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf
from PIL import Image

svg, ico = sys.argv[1:3]
pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_size(svg, 256, 256)
ok, datos = pixbuf.save_to_bufferv("png", [], [])
imagen = Image.open(io.BytesIO(datos)).convert("RGBA")
imagen.save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
