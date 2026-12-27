"""El estilo de la suite («Revista '90», en estilo.css) y su letra, Ubuntu Sans.

La suite fija el tema «Default» de GTK en modo claro, así se ve igual en cualquier Linux y en
Windows: si tomara el tema del sistema (Yaru, Mint-Y, uno oscuro…), cada compu mostraría otra
cosa y el estilo, que es claro, podría quedar ilegible. La letra viaja con la suite (letras/,
con su licencia) por si la compu no la tiene; si no se puede cargar, se usa la del sistema."""

import glob
import os

import gi

gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, PangoCairo  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
CSS = os.path.join(AQUI, "estilo.css")
LETRAS = os.path.join(AQUI, "letras")


def _letras():
    mapa = PangoCairo.FontMap.get_default()
    if not hasattr(mapa, "add_font_file"):      # Pango < 1.56: queda la letra del sistema
        return
    for archivo in sorted(glob.glob(os.path.join(glob.escape(LETRAS), "*.ttf"))):
        try:
            mapa.add_font_file(archivo)
        except GLib.Error:
            pass


def aplicar():
    pantalla = Gdk.Display.get_default()
    ajustes = Gtk.Settings.get_for_display(pantalla)
    ajustes.props.gtk_theme_name = "Default"
    if ajustes.find_property("gtk-interface-color-scheme"):     # GTK 4.20 o más nuevo
        ajustes.props.gtk_interface_color_scheme = Gtk.InterfaceColorScheme.LIGHT
    else:
        ajustes.props.gtk_application_prefer_dark_theme = False
    _letras()
    css = Gtk.CssProvider()
    css.load_from_path(CSS)
    Gtk.StyleContext.add_provider_for_display(pantalla, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
