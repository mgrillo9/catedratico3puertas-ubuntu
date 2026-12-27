"""La portada: las tres puertas, una por programa, algunos autos al azar y la dedicatoria."""

import os
import threading

from gi.repository import Gdk, GLib, Gtk

from . import VERSION, autos, ventana
from .idioma import N_, _
from .programas import INSTAGRAM, PROGRAMAS, SUITE

FONDO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fondo.jpg")

FRASE = N_("Ésta es una app hecha con todo cariño y dedicación para nosotros, los amantes apasionados de los "
           "autos. Eso sí, recuerden que somos una minoría y no le brindamos la facturación necesaria a las "
           "automotrices. Así que si \"el fin justifica los medios\", por cada insulto que demos por un Prius, "
           "Cayenne, Luce, Ford Puma o Eclipse Cross, recordemos que esas 'cosas' financian los autos que nos "
           "gustan a nosotros.")

# Las fotos pegadas a los costados: lado, altura (0 arriba, 1 abajo) e inclinación (clase de CSS).
PEGADAS = [("izquierda", 0.10, "a"), ("izquierda", 0.62, "b"), ("derecha", 0.07, "c")]
FOTO_MIN, FOTO_MAX, AIRE = 150, 300, 26


def _lamina(textura, *clases):
    """Una foto con marco blanco, como recién revelada."""
    foto = Gtk.Picture(paintable=textura, content_fit=Gtk.ContentFit.COVER, can_shrink=True, hexpand=True, vexpand=True)
    marco = Gtk.Box(css_classes=["lamina", *clases])
    marco.append(foto)
    marco.foto = foto
    return marco


class AutoDelDia(Gtk.Window):
    """Muestra una foto en grande; «Otro auto» trae la siguiente."""

    def __init__(self, win):
        super().__init__(transient_for=win, modal=True, title=_("El Auto del Día"), default_width=860,
                         default_height=min(740, max(480, win.get_height() - 60)), css_classes=["auto-del-dia"])
        self.cual, self.cerrada = None, False
        self.lamina = _lamina(None)
        self.lamina.foto.set_content_fit(Gtk.ContentFit.CONTAIN)
        self.rueda = Gtk.Spinner(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, width_request=48,
                                 height_request=48, can_target=False)
        capas = Gtk.Overlay(child=self.lamina, vexpand=True)
        capas.add_overlay(self.rueda)
        self.aviso = Gtk.Label(wrap=True, max_width_chars=70, justify=Gtk.Justification.CENTER,
                               css_classes=["dim-label"], visible=False)
        self.otro = Gtk.Button(label=_("Otro auto"), halign=Gtk.Align.CENTER, css_classes=["principal"])
        self.otro.connect("clicked", lambda _b: self.traer())
        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin_start=22, margin_end=22,
                       margin_top=20, margin_bottom=18)
        for w in (capas, self.aviso, self.otro):
            caja.append(w)
        self.set_child(caja)
        self.set_titlebar(Gtk.HeaderBar(title_widget=Gtk.Label(label=_("El Auto del Día"), css_classes=["title"])))
        teclas = Gtk.ShortcutController()
        teclas.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string("Escape"),
                                         action=Gtk.CallbackAction.new(lambda *_a: self.close() or True)))
        self.add_controller(teclas)
        self.connect("close-request", self._al_cerrar)
        self.set_focus(self.otro)
        self.traer()

    def _al_cerrar(self, _w):
        self.cerrada = True      # si había una foto en camino, al llegar se descarta
        return False

    def traer(self):
        self.otro.set_sensitive(False)
        self.rueda.set_visible(True)
        self.rueda.start()
        threading.Thread(target=self._buscar, args=(self.cual,), daemon=True).start()

    def _buscar(self, anterior):
        try:
            datos, cual, sin_conexion = autos.del_dia(anterior)
            textura = Gdk.Texture.new_from_bytes(GLib.Bytes.new(datos))
        except (GLib.Error, OSError, LookupError):     # una foto dañada, o faltan las incluidas
            textura, cual, sin_conexion = None, anterior, False
        GLib.idle_add(self._mostrar, textura, cual, sin_conexion)

    def _mostrar(self, textura, cual, sin_conexion):
        if self.cerrada:
            return False
        self.rueda.stop()
        self.rueda.set_visible(False)
        self.otro.set_sensitive(True)
        self.otro.grab_focus()
        self.cual = cual
        if textura is not None:
            self.lamina.foto.set_paintable(textura)
            texto = _("Sin conexión: va uno de los autos que vienen con la suite.") if sin_conexion else ""
        else:
            texto = _("Esa foto no se pudo abrir. Probá con otro auto.")
        self.aviso.set_label(texto)
        self.aviso.set_visible(bool(texto))
        return False


class Portada(ventana.Pagina):
    clave = ventana.PORTADA

    def __init__(self, win):
        super().__init__(win)
        self.fondo = Gdk.Texture.new_from_filename(FONDO) if os.path.exists(FONDO) else None
        self.pegadas = []         # se eligen una vez: cambiar el idioma no las cambia
        for ruta in autos.al_azar(len(PEGADAS)):
            try:
                self.pegadas.append(Gdk.Texture.new_from_filename(ruta))
            except GLib.Error:
                pass
        self.construir()

    def construir(self):
        self.header = Gtk.HeaderBar(title_widget=Gtk.Label(label=SUITE, css_classes=["title"]))
        self.header.pack_end(ventana.selector_idioma(self.win))
        self.header.pack_end(ventana.boton_equipo())

        caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, halign=Gtk.Align.CENTER,
                       margin_start=24, margin_end=24, margin_top=22, margin_bottom=12)
        caja.append(Gtk.Label(label=_("¿Qué puerta abrimos?"), css_classes=["titulo"]))
        caja.append(Gtk.Label(label=_("Elegí un programa. También podés tocar 1, 2 o 3."),
                              css_classes=["bajada"], margin_bottom=16))

        puertas = Gtk.Box(spacing=22, homogeneous=True, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                          vexpand=True)
        self.puertas = []
        for i, p in enumerate(PROGRAMAS, start=1):
            contenido = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9, margin_start=16, margin_end=16)
            contenido.append(Gtk.Label(label=str(i), css_classes=["numero"]))
            contenido.append(Gtk.Image(icon_name=p.app_id, pixel_size=92))
            contenido.append(Gtk.Label(label=p.nombre, css_classes=["nombre"], wrap=True, max_width_chars=14,
                                       justify=Gtk.Justification.CENTER))
            contenido.append(Gtk.Label(label=_(p.descripcion), wrap=True, max_width_chars=24, vexpand=True,
                                       justify=Gtk.Justification.CENTER, valign=Gtk.Align.START,
                                       css_classes=["que-hace"]))
            hoja = Gtk.Overlay(child=contenido)
            hoja.add_overlay(Gtk.Box(css_classes=["picaporte"], halign=Gtk.Align.END, valign=Gtk.Align.CENTER,
                                     can_target=False))
            boton = Gtk.Button(child=hoja, css_classes=["puerta", p.color],
                               tooltip_text=_("Abrir {programa} ({numero})", programa=p.nombre, numero=i))
            boton.connect("clicked", lambda _b, clave=p.clave: self.win.ir(clave))
            puertas.append(boton)
            self.puertas.append(boton)
        caja.append(puertas)

        dia = Gtk.Button(label=_("El Auto del Día"), halign=Gtk.Align.CENTER, margin_top=20, css_classes=["dia"],
                         tooltip_text=_("Mostrar un auto al azar de la colección"))
        dia.connect("clicked", lambda _b: AutoDelDia(self.win).present())
        caja.append(dia)

        pie = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, margin_top=18)
        pie.append(Gtk.Label(label=_(FRASE), css_classes=["frase"], wrap=True, max_width_chars=76,
                             justify=Gtk.Justification.CENTER))
        if INSTAGRAM:
            enlace = Gtk.LinkButton(uri=f"https://www.instagram.com/{INSTAGRAM}/",
                                    label=_("Contacto: @{usuario} en Instagram", usuario=INSTAGRAM),
                                    halign=Gtk.Align.CENTER, css_classes=["flat", "contacto"])
            pie.append(enlace)
        pie.append(Gtk.Label(label=f"v{VERSION.removesuffix('.0').replace('~prueba', ' · beta ')}", css_classes=["version"]))
        caja.append(pie)

        capas = Gtk.Overlay(hexpand=True, vexpand=True)
        if self.fondo is not None:
            capas.set_child(Gtk.Picture(paintable=self.fondo, content_fit=Gtk.ContentFit.COVER, can_shrink=True))
        lugares = {}
        for textura, (lado, altura, giro) in zip(self.pegadas, PEGADAS):
            lamina = _lamina(textura, "pegada", giro)
            lamina.set_can_target(False)
            lugares[lamina] = lado, altura
            capas.add_overlay(lamina)
        capas.add_overlay(caja)
        capas.set_measure_overlay(caja, True)
        capas.connect("get-child-position", self._ubicar, caja, lugares)
        self.poner(capas)

    @staticmethod
    def _ubicar(capas, widget, lugar, caja, lugares):
        """Las fotos van en lo que sobra a los costados de las puertas; si la ventana es angosta, no se ven."""
        if widget not in lugares:
            return False
        lado, altura = lugares[widget]
        libre = (capas.get_width() - caja.measure(Gtk.Orientation.HORIZONTAL, -1)[1]) // 2
        ancho = min(FOTO_MAX, libre - 2 * AIRE)
        widget.set_child_visible(ancho >= FOTO_MIN)
        lugar.width = max(ancho, FOTO_MIN)
        lugar.height = lugar.width * 4 // 5
        margen = (libre - lugar.width) // 2
        lugar.x = margen if lado == "izquierda" else capas.get_width() - margen - lugar.width
        lugar.y = int((capas.get_height() - lugar.height) * altura)
        return True

    def tecla(self, nombre):
        numero = {"1": 0, "2": 1, "3": 2, "KP_1": 0, "KP_2": 1, "KP_3": 2}.get(nombre)
        if numero is None:
            return False
        self.puertas[numero].emit("clicked")
        return True
