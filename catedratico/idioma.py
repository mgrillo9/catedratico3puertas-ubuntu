"""Idioma de la suite. Los textos se escriben en español en el código, dentro de `_()`, y
textos_en.py tiene su versión en inglés:

    _("Guardando {n} foto(s)…", n=3)

Un texto sin traducir se ve en español (nunca rompe nada); herramientas/revisar_textos.py
comprueba que no falte ninguno. `N_()` solo marca un texto que se traduce más tarde, para
tablas que se arman al cargar el módulo."""

import locale
import os

from . import ajustes
from .textos_en import EN

IDIOMAS = {"es": "Español", "en": "English"}
_actual = None


def N_(texto):
    return texto


def visible(texto):
    """Un nombre de archivo para mostrar. En Linux puede no ser UTF-8 (discos viejos) y ni GTK ni la terminal
    lo aceptan: la parte ilegible sale como «�». Solo para mostrar: para abrir el archivo va la ruta original."""
    return texto.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def _(texto, **valores):
    if actual() == "en":
        texto = EN.get(texto, texto)
    if valores:
        texto = texto.format(**{k: visible(v) if isinstance(v, str) else v for k, v in valores.items()})
    return texto


def plural(n, uno, varios):
    """«1 foto», «3 fotos». Recibe las palabras ya traducidas."""
    return f"{n} {uno if n == 1 else varios}"


def _detectar():
    """El primer uso: lo que diga el sistema. Quien ya usaba la suite antes de que hubiera
    idiomas la venía usando en español, y así sigue."""
    for carpeta in ("chau-patente", "filtrando-la-voiture", "late-nola", "tapa-patentes", "filtra-autos"):
        if os.path.isdir(os.path.join(ajustes.CONFIG, carpeta)):
            return "es"
    try:
        from gi.repository import GLib
        nombres = GLib.get_language_names()
    except Exception:
        nombres = [os.environ.get(v, "") for v in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")]
    primero = next((n for n in nombres if n), "")
    return "es" if primero.lower().startswith("es") else "en"


def actual():
    global _actual
    if _actual is None:
        pedido = os.environ.get("CATEDRATICO_IDIOMA") or ajustes.leer().get("idioma")
        _actual = pedido if pedido in IDIOMAS else _detectar()
        _avisar_a_gtk()
    return _actual


def fijar(codigo):
    """Cambia el idioma y lo recuerda para todos los programas de la suite."""
    global _actual
    if codigo not in IDIOMAS:
        return
    _actual = codigo
    ajustes.guardar(idioma=codigo)
    _avisar_a_gtk()


def _avisar_a_gtk():
    """Los textos propios de GTK (el selector de carpetas, «Cancelar»…) salen de gettext, que
    mira LANGUAGE. Llamar a textdomain() le hace olvidar lo que ya había traducido."""
    os.environ["LANGUAGE"] = _actual
    try:
        locale.textdomain("catedratico-3-puertas")
    except (AttributeError, OSError):  # en Windows, Python no trae estas funciones
        pass


def fecha(ts):
    from gi.repository import GLib
    formato = "%Y-%m-%d %H:%M" if actual() == "en" else "%d/%m/%Y %H:%M"
    return GLib.DateTime.new_from_unix_local(int(ts)).format(formato)


def duracion(s):
    s = int(s)
    if s >= 3600:
        return f"{s // 3600} h {s % 3600 // 60:02d} min"
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"
