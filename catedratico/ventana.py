"""La ventana única de la suite. Adentro viven la portada y los programas, cada uno en su
página: al pasar de uno a otro nada se cierra, así que lo que estaba abierto sigue abierto y
lo que estaba trabajando sigue trabajando.

Cada programa es una `Pagina`. La ventana pone alrededor lo que es común a todos: la barra
para cambiar de programa, el idioma, el escaneo del equipo, los atajos y el aviso al cerrar."""

import importlib
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from . import equipo, estilo, idioma
from .idioma import _
from .programas import POR_CLAVE, PROGRAMAS, SUITE, SUITE_ID

PORTADA = "portada"


class Pagina(Gtk.Box):
    """Base de cada programa. Las subclases definen `clave` y `construir()`, y lo que haga
    falta de los demás métodos."""

    clave = ""

    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, css_classes=["pagina", f"pag-{self.clave}"],
                         hexpand=True, vexpand=True)
        self.win, self.app = win, win.get_application()
        self.header = None        # la barra de título mientras esta página está a la vista
        self.acciones = None      # abrir, carpeta y guardar: a la derecha de la barra para cambiar de programa
        self.trabajo = None       # qué está haciendo («3 de 20»), o None si no trabaja

    # --- lo que implementa cada programa ---------------------------------------------
    def construir(self):
        """Crea los widgets con los textos en el idioma actual: `self.header` y el contenido,
        con `self.poner(widget)`. Se vuelve a llamar al cambiar el idioma, así que el estado
        (fotos, carpeta, ajustes) no se crea acá."""
        raise NotImplementedError

    def restaurar(self):
        """Después de reconstruir: vuelve a mostrar el estado que había."""

    def abrir(self, rutas):
        """Archivos o carpetas pasados al abrir el programa."""

    def soltar(self, rutas):
        """Archivos o carpetas arrastrados a la ventana. Devuelve True si sirvieron."""
        return False

    def atajo(self, nombre):
        """«abrir» (Ctrl+O), «guardar» (Ctrl+S) o «buscar» (Ctrl+F). True si lo usó."""
        return False

    def tecla(self, nombre):
        """Una tecla suelta que nadie más usó (nombre de Gdk). True si la usó."""
        return False

    def impide_cerrar(self):
        """None, o ("esperar" | "preguntar", título, detalle)."""
        return None

    def al_cerrar(self):
        """La ventana se cierra: soltar bloqueos y guardar lo que haga falta."""

    # --- lo que da la suite --------------------------------------------------------------
    @property
    def nombre(self):
        return POR_CLAVE[self.clave].nombre

    def poner(self, contenido):
        while hijo := self.get_first_child():
            self.remove(hijo)
        self.append(contenido)

    def retraducir(self):
        self.construir()
        self.restaurar()

    def a_la_vista(self):
        return self.win.is_active() and self.win.actual is self

    def set_trabajo(self, texto):
        if texto != self.trabajo:
            self.trabajo = texto
            self.win.actualizar_barra()


def selector_idioma(win):
    codigos = list(idioma.IDIOMAS)
    dd = Gtk.DropDown.new_from_strings(list(idioma.IDIOMAS.values()))
    dd.set_selected(codigos.index(idioma.actual()))
    dd.set_tooltip_text("Idioma · Language")
    dd.set_valign(Gtk.Align.CENTER)
    dd.connect("notify::selected", lambda d, _p: win.cambiar_idioma(codigos[d.get_selected()]))
    return dd


def _panel_equipo():
    """Lo que encontró el escaneo y cómo se reparte el trabajo en esta compu."""
    e = equipo.actual()
    caja = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=10, margin_end=10,
                   margin_top=8, margin_bottom=8)
    caja.append(Gtk.Label(label=_("Tu equipo"), xalign=0, css_classes=["heading"]))
    datos = Gtk.Grid(column_spacing=16, row_spacing=3)
    if e.lentos:
        nucleos = _("{n} ({rapidos} rápidos y {lentos} de bajo consumo), {hilos} hilos",
                    n=e.nucleos, rapidos=e.rapidos, lentos=e.lentos, hilos=e.hilos)
    else:
        nucleos = _("{n}, {hilos} hilos", n=e.nucleos, hilos=e.hilos)
    filas = [(_("Procesador"), e.cpu or _("no se pudo identificar")), (_("Núcleos"), nucleos),
             (_("Memoria"), f"{e.ram_gb:.0f} GB" if e.ram_gb else _("no se pudo saber"))]
    for i, (que, valor) in enumerate(filas):
        datos.attach(Gtk.Label(label=que, xalign=0, css_classes=["dim-label"]), 0, i, 1, 1)
        datos.attach(Gtk.Label(label=valor, xalign=0, selectable=False), 1, i, 1, 1)
    caja.append(datos)

    caja.append(Gtk.Label(label=_("Cómo se aprovecha"), xalign=0, css_classes=["heading"], margin_top=8))
    reparto = Gtk.Grid(column_spacing=16, row_spacing=3)
    fila = 0
    for clave, perfiles in (("chaupatente", equipo.perfiles_relleno(e)), ("filtrandolavoiture", equipo.perfiles_filtro(e))):
        for i, (perfil, p) in enumerate(perfiles.items()):
            reparto.attach(Gtk.Label(label=POR_CLAVE[clave].nombre if i == 0 else "", xalign=0), 0, fila, 1, 1)
            reparto.attach(Gtk.Label(label=_(perfil), xalign=0, css_classes=["dim-label"]), 1, fila, 1, 1)
            fotos = idioma.plural(p["workers"], _("foto a la vez"), _("fotos a la vez"))
            hilos = idioma.plural(p["threads"], _("hilo"), _("hilos"))
            reparto.attach(Gtk.Label(label=f"{fotos} × {hilos}", xalign=0), 2, fila, 1, 1)
            fila += 1
    caja.append(reparto)
    caja.append(Gtk.Label(
        label=_("Se escanea solo cada vez que abrís la suite. La IA corre en el procesador: no usa la placa "
                "de video ni internet. Late, Nola compara varios archivos a la vez si la carpeta está en un SSD."),
        xalign=0, wrap=True, max_width_chars=56, css_classes=["dim-label", "chico"], margin_top=6))
    return caja


def boton_equipo():
    boton = Gtk.MenuButton(icon_name="computer-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text=_("Tu equipo: lo que se detectó y cómo se aprovecha"))
    pop = Gtk.Popover()
    pop.connect("show", lambda p: p.set_child(_panel_equipo()))
    pop.set_child(_panel_equipo())
    boton.set_popover(pop)
    return boton


class Ventana(Gtk.ApplicationWindow):
    def __init__(self, app):
        ancho, alto = self._tamano_inicial()
        super().__init__(application=app, title=SUITE, default_width=ancho, default_height=alto)
        self.actual = None
        self.paginas = {}          # clave -> Pagina ya creada
        self.cerrar_igual = False
        self.pila = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=120,
                              hexpand=True, vexpand=True, vhomogeneous=False, hhomogeneous=False)
        self.barra = Gtk.Box(spacing=4, css_classes=["barra-suite"], visible=False)
        raiz = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        raiz.append(self.barra)
        raiz.append(self.pila)
        self.set_child(raiz)
        self._armar_barra()

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._soltado)
        self.add_controller(drop)
        teclas = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)

        def atajo(tecla, funcion):
            teclas.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(tecla),
                                             action=Gtk.CallbackAction.new(lambda *_a: bool(funcion()))))

        for tecla, nombre in (("<Control>o", "abrir"), ("<Control>s", "guardar"), ("<Control>f", "buscar")):
            atajo(tecla, lambda nombre=nombre: self.actual is not None and self.actual.atajo(nombre))
        for i, clave in enumerate([PORTADA] + [p.clave for p in PROGRAMAS]):   # Ctrl+0 portada, Ctrl+1/2/3
            atajo(f"<Control>{i}", lambda clave=clave: self.ir(clave) or True)
            atajo(f"<Control>KP_{i}", lambda clave=clave: self.ir(clave) or True)
        self.add_controller(teclas)
        sueltas = Gtk.EventControllerKey()
        sueltas.connect("key-pressed", lambda _c, tecla, _codigo, estado: self.actual is not None
                        and not estado & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK)
                        and self.actual.tecla(Gdk.keyval_name(tecla) or ""))
        self.add_controller(sueltas)
        self.connect("close-request", self._al_cerrar)

    @staticmethod
    def _tamano_inicial():
        """1360x860, o lo que entre en la pantalla (en una notebook de 1366x768, menos)."""
        ancho, alto = 1360, 860
        monitores = Gdk.Display.get_default().get_monitors()
        if monitores.get_n_items():
            g = monitores.get_item(0).get_geometry()
            ancho, alto = min(ancho, max(800, g.width - 40)), min(alto, max(560, g.height - 90))
        return ancho, alto

    # --- barra para cambiar de programa -------------------------------------------------
    def _armar_barra(self):
        while hijo := self.barra.get_first_child():
            self.barra.remove(hijo)
        inicio = Gtk.Button(icon_name="go-home-symbolic", css_classes=["flat"],
                            tooltip_text=_("Volver a la portada (Ctrl+0)"))
        inicio.connect("clicked", lambda _b: self.ir(PORTADA))
        self.barra.append(inicio)
        self.botones = {}
        for i, p in enumerate(PROGRAMAS, start=1):
            contenido = Gtk.Box(spacing=7)
            contenido.append(Gtk.Image(icon_name=p.app_id, pixel_size=20))
            contenido.append(Gtk.Label(label=p.nombre, ellipsize=Pango.EllipsizeMode.END))   # cede lugar si falta
            ruedita = Gtk.Spinner(visible=False)
            contenido.append(ruedita)
            boton = Gtk.ToggleButton(child=contenido, css_classes=["flat", "programa"])
            boton.ruedita, boton.ayuda = ruedita, f"{p.nombre}: {_(p.descripcion)} (Ctrl+{i})"
            boton.connect("clicked", lambda _b, clave=p.clave: self.ir(clave))
            self.botones[p.clave] = boton
            self.barra.append(boton)
        self.barra.append(Gtk.Box(hexpand=True))
        self.ranura = Gtk.Box()          # acá van las acciones de la página que se ve
        self.barra.append(self.ranura)
        self.actualizar_barra()

    def actualizar_barra(self):
        for clave, boton in self.botones.items():
            pagina = self.paginas.get(clave)
            boton.set_active(self.actual is not None and self.actual.clave == clave)
            trabajo = pagina.trabajo if pagina else None
            boton.ruedita.set_visible(bool(trabajo))
            boton.ruedita.set_spinning(bool(trabajo))
            boton.set_tooltip_text(_("Trabajando: {que}", que=trabajo) if trabajo else boton.ayuda)

    # --- páginas ------------------------------------------------------------------------
    def _crear(self, clave):
        if clave == PORTADA:
            from .portada import Portada
            pagina = Portada(self)
        else:
            pagina = importlib.import_module(clave + ".app").Vista(self)
        self.paginas[clave] = pagina
        self.pila.add_named(pagina, clave)
        return pagina

    def ir(self, clave, rutas=()):
        """Pasa a la portada o a un programa. La primera vez que se entra a uno, se carga."""
        try:
            pagina = self.paginas.get(clave) or self._crear(clave)
        except Exception as ex:   # falta una librería o un archivo: la suite sigue andando
            import traceback
            traceback.print_exc()
            self.paginas.pop(clave, None)
            self.actualizar_barra()
            nombre = POR_CLAVE[clave].nombre if clave in POR_CLAVE else SUITE
            self.avisar(_("No se pudo abrir {nombre}", nombre=nombre), str(ex) or type(ex).__name__)
            return False
        self.actual = pagina
        self._vestir(pagina)
        self.pila.set_visible_child(pagina)
        if rutas:
            pagina.abrir(rutas)
        return True

    def _vestir(self, pagina):
        """Título, ícono y barra de título de la página que se ve."""
        programa = POR_CLAVE.get(pagina.clave)
        if programa and not getattr(pagina.header, "con_comunes", False):
            pagina.header.pack_end(selector_idioma(self))
            pagina.header.pack_end(boton_equipo())
            pagina.header.con_comunes = True
        while hijo := self.ranura.get_first_child():
            self.ranura.remove(hijo)
        if pagina.acciones:
            self.ranura.append(pagina.acciones)
        self.set_titlebar(pagina.header)
        self.set_title(programa.nombre if programa else SUITE)
        self.set_icon_name(programa.app_id if programa else SUITE_ID)
        self.barra.set_visible(programa is not None)
        self.actualizar_barra()

    def cambiar_idioma(self, codigo):
        if codigo == idioma.actual():
            return
        idioma.fijar(codigo)
        # En el próximo respiro: quien llama es el selector, y está por ser reemplazado.
        GLib.idle_add(self._retraducir)

    def _retraducir(self):
        self._armar_barra()
        for pagina in self.paginas.values():
            pagina.retraducir()
        if self.actual is not None:
            self._vestir(self.actual)
        return False

    def _soltado(self, _t, valor, _x, _y):
        rutas = [f.get_path() for f in valor.get_files() if f.get_path()]
        return bool(rutas) and self.actual is not None and bool(self.actual.soltar(rutas))

    # --- avisos y cierre ------------------------------------------------------------------
    def avisar(self, mensaje, detalle=""):
        Gtk.AlertDialog(message=mensaje, detail=detalle, buttons=[_("Bueno")]).choose(self, None, None)

    def _al_cerrar(self, _w):
        motivos = [(p, m) for p in self.paginas.values() if (m := p.impide_cerrar())]
        esperar = next(((p, m) for p, m in motivos if m[0] == "esperar"), None)
        if esperar:
            pagina, (_tipo, titulo, detalle) = esperar
            self.ir(pagina.clave)
            self.avisar(titulo, detalle)
            return True
        if motivos and not self.cerrar_igual:
            detalle = "\n".join(f"{p.nombre}: {m[2]}" if len(motivos) > 1 else m[2] for p, m in motivos)
            dlg = Gtk.AlertDialog(message=motivos[0][1][1], detail=detalle,
                                  buttons=[_("Seguir trabajando"), _("Cerrar igual")],
                                  cancel_button=0, default_button=0)
            dlg.choose(self, None, self._respuesta_cierre)
            return True
        for pagina in self.paginas.values():
            pagina.al_cerrar()
        return False

    def _respuesta_cierre(self, dlg, res):
        try:
            eleccion = dlg.choose_finish(res)
        except GLib.Error:
            return
        if eleccion == 1:
            self.cerrar_igual = True
            self.close()


class Suite(Gtk.Application):
    def __init__(self, clave, rutas=()):
        # La portada es única: abrirla de nuevo trae la ventana que ya está. Los accesos
        # directos a un programa abren siempre una ventana propia.
        app_id = POR_CLAVE[clave].app_id if clave in POR_CLAVE else SUITE_ID
        flags = Gio.ApplicationFlags.NON_UNIQUE if clave in POR_CLAVE else Gio.ApplicationFlags.DEFAULT_FLAGS
        super().__init__(application_id=app_id, flags=flags)
        self.clave, self.rutas = clave, list(rutas)

    def do_startup(self):
        Gtk.Application.do_startup(self)
        estilo.aplicar()

    def do_activate(self):
        win = self.get_active_window()
        if win is None:
            Gtk.Window.set_default_icon_name(self.get_application_id())
            win = Ventana(self)
            if not win.ir(self.clave, self.rutas):
                win.ir(PORTADA)
        win.present()


def ejecutar(clave=PORTADA, rutas=()):
    """Abre la suite directamente en un programa (o en la portada)."""
    programa = POR_CLAVE.get(clave)
    # El panel agrupa ventanas por WM_CLASS: que coincida con el .desktop de cada acceso.
    GLib.set_prgname(programa.app_id if programa else SUITE_ID)
    GLib.set_application_name(programa.nombre if programa else SUITE)
    idioma.actual()   # antes de que arranque GTK, para que sus textos salgan en el mismo idioma
    return Suite(clave, rutas).run([sys.argv[0]])
