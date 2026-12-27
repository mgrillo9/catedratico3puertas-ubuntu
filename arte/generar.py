"""Dibuja el fondo de la portada y los íconos de la suite: escribe los .svg de packaging/ y
catedratico/fondo.jpg. Todo es dibujo propio (siluetas genéricas, sin marcas).

    python3 arte/generar.py"""

import io
import os
import random

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gio, GdkPixbuf
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Un hatchback de tres puertas de costado, mirando a la derecha, en una caja de 400 x 135.
CARROCERIA = ("M24 104 C14 102 10 94 11 84 C11 68 15 58 26 50 C38 26 50 12 74 8 C110 3 150 3 176 6 "
              "C206 9 230 24 262 46 C300 49 340 53 362 62 C382 70 390 80 389 92 C389 100 384 104 376 104 "
              "L353 104 A35 35 0 0 0 283 104 L120 104 A35 35 0 0 0 50 104 Z")
VIDRIO_TRASERO = "M46 46 C54 31 62 21 78 18 L112 15 L116 46 Z"
VIDRIO_PUERTA = "M122 15 C142 13 160 13 174 15 C196 19 216 31 238 46 L126 46 Z"
PUERTA = "M121 13 L121 92 C160 96 210 96 236 92 C246 78 248 62 243 47"


def auto(color, vidrio, detalle, faro="#ffe9a8", ruedas="#0c0d18", llanta="#c9cede", linea=2.5):
    r = [f'<path d="{CARROCERIA}" fill="{color}"/>',
         f'<path d="{VIDRIO_TRASERO}" fill="{vidrio}"/><path d="{VIDRIO_PUERTA}" fill="{vidrio}"/>',
         f'<path d="{PUERTA}" fill="none" stroke="{detalle}" stroke-width="{linea}"/>',
         f'<rect x="132" y="56" width="20" height="5" rx="2.5" fill="{detalle}"/>',
         f'<path d="M352 66 C368 69 379 74 385 82 L364 80 C356 78 352 73 352 66 Z" fill="{faro}"/>',
         f'<path d="M12 66 L28 62 L26 76 L11 78 Z" fill="#ff4d4d"/>']
    for cx in (85, 318):
        r.append(f'<circle cx="{cx}" cy="104" r="28" fill="{ruedas}"/><circle cx="{cx}" cy="104" r="17" fill="{llanta}"/>'
                 f'<circle cx="{cx}" cy="104" r="5" fill="{ruedas}"/>')
        r += [f'<path d="M{cx} 104 L{cx} 88" stroke="{ruedas}" stroke-width="3.4" transform="rotate({a} {cx} 104)"/>'
              for a in range(0, 360, 72)]
    return "".join(r)


# --- íconos ---------------------------------------------------------------------------------

def icono(claro, oscuro, dibujo):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{claro}"/><stop offset="1" stop-color="{oscuro}"/></linearGradient>
    <linearGradient id="b" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".28"/><stop offset=".5" stop-color="#fff" stop-opacity="0"/></linearGradient>
    <clipPath id="c"><rect x="6" y="6" width="116" height="116" rx="28"/></clipPath>
  </defs>
  <rect x="6" y="6" width="116" height="116" rx="28" fill="url(#f)"/>
  <g clip-path="url(#c)">{dibujo}</g>
  <rect x="7.5" y="7.5" width="113" height="113" rx="26.5" fill="none" stroke="url(#b)" stroke-width="3"/>
</svg>
'''


ICONOS = {
    # Atardecer, ruta y un tres puertas.
    "ar.mg.Catedratico3Puertas": icono("#3a2a78", "#ff7a4d", f'''
    <circle cx="64" cy="66" r="31" fill="#ffd27a"/>
    <rect x="0" y="84" width="128" height="44" fill="#1d1a38"/>
    <path d="M14 108 h20 M46 108 h20 M78 108 h20 M110 108 h20" stroke="#ffd27a" stroke-width="4" stroke-linecap="round"/>
    <g transform="translate(14 59) scale(.25)">{auto("#ffffff", "#2b2553", "#9a93c4", linea=6)}</g>'''),
    # La patente que se borra: de un lado las letras, del otro ya no hay nada.
    "ar.mg.ChauPatente": icono("#4f8dff", "#1b3fae", '''
    <clipPath id="p"><path d="M10 34 L76 34 C80 45 77 53 82 60 C90 70 80 80 88 94 L10 94 Z"/></clipPath>
    <g transform="rotate(-6 64 64)">
      <rect x="18.5" y="42.5" width="91" height="43" rx="9" fill="none" stroke="#fff" stroke-width="2.5" stroke-dasharray="1 7" stroke-linecap="round" opacity=".7"/>
      <g clip-path="url(#p)">
        <rect x="17" y="41" width="94" height="46" rx="9" fill="#fff"/>
        <rect x="22.500" y="46.500" width="83" height="35" rx="5" fill="none" stroke="#c4d2f5" stroke-width="2.5"/>
        <g fill="#1b2a5c"><rect x="30" y="54" width="11" height="20" rx="2.5"/><rect x="46" y="54" width="11" height="20" rx="2.5"/><rect x="62" y="54" width="11" height="20" rx="2.5" opacity=".35"/></g>
      </g>
    </g>
    <g fill="#fff">
      <path d="M92 38 l4 10 10 4 -10 4 -4 10 -4 -10 -10 -4 10 -4 Z"/>
      <path d="M104 70 l2.6 6.4 6.4 2.6 -6.4 2.6 -2.6 6.4 -2.6 -6.4 -6.4 -2.6 6.4 -2.6 Z" opacity=".85"/>
    </g>'''),
    # Una foto con auto que se queda y otra que se va.
    "ar.mg.FiltrandoLaVoiture": icono("#35c98a", "#0c6b52", f'''
    <g transform="rotate(13 88 50)" opacity=".5">
      <rect x="60" y="24" width="48" height="52" rx="5" fill="#fff"/><rect x="65" y="29" width="38" height="32" rx="2" fill="#0c6b52"/>
    </g>
    <g transform="rotate(-6 56 68)">
      <rect x="18" y="34" width="76" height="70" rx="6" fill="#fff"/>
      <rect x="24" y="40" width="64" height="46" rx="3" fill="#ffcf7d"/><rect x="24" y="74" width="64" height="12" fill="#2c3350"/>
      <g transform="translate(27 57) scale(.145)">{auto("#0c6b52", "#d9fff0", "#0a4f3d", linea=9)}</g>
    </g>
    <circle cx="94" cy="94" r="17" fill="#fff"/><path d="M86 94 l6 6 11 -12" fill="none" stroke="#0f8a66" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round"/>'''),
    # Dos fotos iguales: la repetida, punteada.
    "ar.mg.LateNola": icono("#ffa24a", "#d2441f", '''
    <rect x="50" y="22" width="54" height="62" rx="7" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="8 6" stroke-linecap="round" opacity=".9"/>
    <rect x="24" y="42" width="54" height="62" rx="7" fill="#fff"/>
    <rect x="30" y="48" width="42" height="34" rx="3" fill="#ffd9b0"/>
    <path d="M30 82 l13 -17 9 10 7 -8 13 15 Z" fill="#d2441f"/><circle cx="61" cy="57" r="4.5" fill="#d2441f"/>
    <rect x="32" y="89" width="26" height="5" rx="2.5" fill="#f0b08a"/>
    <g fill="#fff"><rect x="86" y="92" width="24" height="6.5" rx="3.2"/><rect x="86" y="103" width="24" height="6.5" rx="3.2"/></g>'''),
}


# --- fondo de la portada -----------------------------------------------------------------------

def fondo(w=1920, h=1200):
    """Tapa de revista: papel con trama, el sol de los ochenta en bandas, las franjas de calco
    y un tres puertas."""
    azar = random.Random(11)
    p = [f'''<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">
  <defs>
    <pattern id="trama" width="22" height="22" patternUnits="userSpaceOnUse"><circle cx="11" cy="11" r="4" fill="#d52b1e"/></pattern>
    <radialGradient id="desv" cx="1" cy="0" r="1"><stop offset="0" stop-color="#fff"/><stop offset=".7" stop-color="#fff" stop-opacity="0"/></radialGradient>
    <mask id="m"><rect width="{w}" height="{h}" fill="url(#desv)"/></mask>
    <clipPath id="sol"><circle cx="1690" cy="640" r="290"/></clipPath>
  </defs>
  <rect width="{w}" height="{h}" fill="#f3ede2"/>''']
    for _ in range(1500):   # papel
        p.append(f'<circle cx="{azar.random() * w:.0f}" cy="{azar.random() * h:.0f}" r="1.2" fill="#b9a98c" opacity="{azar.uniform(.15, .4):.2f}"/>')
    p.append(f'<rect width="{w}" height="{h}" fill="url(#trama)" mask="url(#m)" opacity=".35"/>')
    # Sol de los ochenta, en bandas.
    colores = ["#f6c445", "#f5a13a", "#f08a24", "#e8612a", "#d52b1e", "#a8201a"]
    g = ['<g clip-path="url(#sol)">']
    for i, c in enumerate(colores):
        alto = 110 - i * 8
        y = 230 + sum(110 - j * 8 + 14 for j in range(i))
        g.append(f'<rect x="1380" y="{y + 110}" width="640" height="{alto}" fill="{c}"/>')
    g.append("</g>")
    p += g
    # Franjas de calco que cruzan la hoja, como en los costados de los hatch de los ochenta.
    for i, c in enumerate(("#d52b1e", "#f08a24", "#f6c445")):
        y = 905 + i * 22
        p.append(f'<path d="M0 {y} L{w} {y - 120} L{w} {y - 106} L0 {y + 14} Z" fill="{c}"/>')
    p.append('<g transform="translate(1500 880)"><ellipse cx="200" cy="134" rx="200" ry="7" fill="#1d1b19" opacity=".25"/>'
             + auto("#1d1b19", "#f3ede2", "#f3ede2", faro="#f6c445", ruedas="#1d1b19", llanta="#f3ede2") + '</g>')
    p.append("</svg>")
    return "".join(p)


def dibujar(svg, ancho, alto):
    flujo = Gio.MemoryInputStream.new_from_data(svg.encode(), None)
    pb = GdkPixbuf.Pixbuf.new_from_stream_at_scale(flujo, ancho, alto, False, None)
    _ok, datos = pb.save_to_bufferv("png", [], [])
    return Image.open(io.BytesIO(datos))


if __name__ == "__main__":
    for nombre, svg in ICONOS.items():
        with open(os.path.join(RAIZ, "packaging", nombre + ".svg"), "w", encoding="utf-8") as f:
            f.write(svg)
    destino = os.path.join(RAIZ, "catedratico", "fondo.jpg")
    dibujar(fondo(), 1920, 1200).convert("RGB").save(destino, quality=90, optimize=True, progressive=True)
    print("íconos:", len(ICONOS), "· fondo:", os.path.getsize(destino) // 1024, "KB")
