"""Filtrando La Voiture (suite Catedrático 3 Puertas): separa las fotos de autos del resto. Su
página en la ventana de la suite y el modo terminal."""

import argparse
import os
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Gio, GLib, GObject, Graphene, Gtk, Pango

from catedratico import sistema, ventana
from catedratico.idioma import N_, _, duracion, plural, visible
from catedratico.programas import POR_CLAVE

from . import ia
from . import trabajo as tj

ORDERS = {"nombre": N_("Por nombre"), "dudosas": N_("Dudosas primero")}



def profile_help(name):
    """Qué hace cada esfuerzo en esta compu (los números salen del escaneo)."""
    fotos = plural(tj.PROFILES[name]["workers"], _("foto a la vez"), _("fotos a la vez"))
    if name == "Máximo":
        return _("Lo más rápido posible: {fotos}, una por núcleo rápido.", fotos=fotos)
    if name == "Normal":
        return _("{fotos}, y lo que uses al lado siempre tiene prioridad.", fotos=fotos)
    return _("Casi no se nota ni en el ventilador: {fotos}, prioridad mínima y pausas.", fotos=fotos)


class Entry(GObject.Object):
    __gtype_name__ = "FiltrandoLaVoitureEntry"

    def __init__(self, item):
        super().__init__()
        self.item = item
        self.texture = None
        self.shown = False   # ya está en una columna

    def get_texture(self):
        if self.texture is None and self.item.thumb:
            data, w, h = self.item.thumb
            self.texture = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(data), w * 3)
            self.item.thumb = None  # la textura ya tiene su copia
        return self.texture


class Column:
    """Una columna de miniaturas con su cabecera y su botón de acción."""

    def __init__(self, vista, cars):
        self.vista, self.cars = vista, cars
        self.store = Gio.ListStore(item_type=Entry)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._setup)
        factory.connect("bind", self._bind)
        # Selección como en Thunar: click elige una, Ctrl/Shift+click o arrastrar sobre
        # la grilla eligen varias, Ctrl+A todas. Doble click o Enter las pasa de columna.
        self.sel = Gtk.MultiSelection(model=self.store)
        self.sel.connect("selection-changed", lambda *_: self.update_pass_button())
        self.grid = Gtk.GridView(model=self.sel, factory=factory, min_columns=1, max_columns=40,
                                 enable_rubberband=True)
        self.grid.connect("activate", self._activated)
        scroller = Gtk.ScrolledWindow(child=self.grid, vexpand=True, hexpand=True,
                                      hscrollbar_policy=Gtk.PolicyType.NEVER)

        self.title = Gtk.Label(xalign=0, css_classes=["titulo-columna"])
        self.subtitle = Gtk.Label(xalign=0, css_classes=["dim-label", "chico"], ellipsize=Pango.EllipsizeMode.END)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, hexpand=True)
        texts.append(self.title)
        texts.append(self.subtitle)
        self.pass_btn = Gtk.Button(sensitive=False, valign=Gtk.Align.CENTER,
                                   tooltip_text=_("Pasa las fotos seleccionadas a la otra columna\n"
                                                "(también con doble click o Enter)"))
        self.pass_btn.connect("clicked", lambda _b: vista.move_selected(self))
        head = Gtk.Box(spacing=8, css_classes=["cabecera", "cabecera-autos" if cars else "cabecera-papelera"])
        head.append(texts)
        head.append(self.pass_btn)

        self.empty = Gtk.Label(label="", css_classes=["dim-label"], vexpand=True, wrap=True,
                               justify=Gtk.Justification.CENTER)
        self.stack = Gtk.Stack()
        self.stack.add_named(scroller, "grid")
        self.stack.add_named(self.empty, "empty")

        self.button = Gtk.Button(css_classes=["suggested-action" if cars else "destructive-action"],
                                 halign=Gtk.Align.END, sensitive=False)
        self.button.connect("clicked", vista.on_move if cars else vista.on_trash)

        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                           margin_start=10, margin_end=10, margin_top=4, margin_bottom=8)
        self.box.append(head)
        self.box.append(self.stack)
        self.box.append(self.button)

    def _setup(self, _f, li):
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.CONTAIN, can_shrink=True,
                          width_request=ia.THUMB[0], height_request=ia.THUMB[1])
        name = Gtk.Label(ellipsize=Pango.EllipsizeMode.MIDDLE, width_chars=20, max_width_chars=20,
                         css_classes=["chico"])
        tag = Gtk.Label(css_classes=["chico"])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, css_classes=["celda"])
        box.append(pic)
        box.append(name)
        box.append(tag)
        click = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)  # el click izquierdo es de la grilla
        click.connect("released", self._right_clicked, li)
        box.add_controller(click)
        box.parts = (pic, name, tag)
        box.li = li
        li.set_child(box)

    def _bind(self, _f, li):
        e, box = li.get_item(), li.get_child()
        it = e.item
        pic, name, tag = box.parts
        pic.set_paintable(e.get_texture())
        name.set_text(visible(os.path.basename(it.path)))
        pct = round((it.prob or 0) * 100)
        if it.manual is not None:
            tag.set_text(_("elegida a mano"))
            tag.set_css_classes(["chico", "tag-mano"])
        else:
            tag.set_text(_("auto {pct}%", pct=pct))
            tag.set_css_classes(["chico", "tag-auto" if self.cars else "dim-label"])
        tip = [visible(it.rel), _("La IA dice: {pct}% auto (se parece a «{frase}»)", pct=pct, frase=it.phrase)]
        if it.companions:
            tip.append(_("Va junto con: ") + ", ".join(visible(os.path.basename(c)) for c in it.companions))
        tip.append(GLib.format_size(it.size))
        tip.append(_("Doble click: pasar a la otra columna · Click derecho: abrir"))
        box.set_tooltip_text("\n".join(tip))
        box.set_css_classes(["celda", "a-mano"] if it.manual is not None else ["celda"])

    def _right_clicked(self, _gesture, _n, _x, _y, li):
        e = li.get_item()
        if e is not None:
            Gtk.FileLauncher(file=Gio.File.new_for_path(e.item.path)).launch(self.vista.win, None, None)

    def _activated(self, _grid, pos):
        """Doble click o Enter: pasa la foto (y las demás seleccionadas)."""
        if not self.sel.is_selected(pos):
            self.sel.select_item(pos, True)
        self.vista.move_selected(self, focus_pos=pos)

    def selected_positions(self):
        bs = self.sel.get_selection()
        return [bs.get_nth(i) for i in range(bs.get_size())]

    def update_pass_button(self):
        n = self.sel.get_selection().get_size()
        if self.cars:
            self.pass_btn.set_label(_("Pasar {n} al resto →", n=n) if n else _("Pasar al resto →"))
        else:
            self.pass_btn.set_label(_("← Pasar {n} a autos", n=n) if n else _("← Pasar a autos"))
        self.pass_btn.set_sensitive(n > 0 and not self.vista.busy)

    def _cells(self):
        """(entrada, y, x en pantalla, alto) de las celdas dibujadas ahora."""
        sw = self.grid.get_parent()
        ch = self.grid.get_first_child()
        while ch:
            box = ch.get_first_child()
            li = getattr(box, "li", None)
            if li is not None and li.get_item() is not None and ch.get_mapped() and ch.get_child_visible():
                ok, p = ch.compute_point(sw, Graphene.Point())
                if ok:
                    yield li.get_item(), p.y, p.x, ch.get_height()
            ch = ch.get_next_sibling()

    def _hold_view(self, removed):
        """Que lo que se está mirando no se mueva al sacar fotos. GTK ancla la vista en
        una foto, y si justo esa se va, reacomoda todo y la grilla «salta».

        Regla: la foto visible de más arriba queda en su lugar; si es una de las que se
        van, la primera que se queda pasa a ocupar su hueco (como al borrar en Thunar)."""
        page = self.grid.get_parent().get_vadjustment().get_page_size()
        visible = sorted(((y, x, e) for e, y, x, h in self._cells() if y + h > 0 and y < page),
                         key=lambda t: (t[0], t[1]))
        if not visible:
            return
        top_y = visible[0][0]
        if visible[0][2] not in removed:
            ref, target = visible[0][2], top_y
        else:
            ref = next((e for y, x, e in visible if e not in removed), None)
            target = top_y
        clock = self.grid.get_frame_clock()
        if ref is None or clock is None:
            return

        def after_layout(clk):
            clk.disconnect(handler[0])
            y = next((y for e, y, _x, _h in self._cells() if e is ref), None)
            if y is not None and abs(y - target) > 0.5:
                adj = self.grid.get_vadjustment()
                adj.set_value(adj.get_value() + (y - target))

        # Después de que GTK acomodó la grilla y antes de dibujar: no se llega a ver el salto.
        handler = [clock.connect_after("layout", after_layout)]

    def remove_positions(self, positions, focus_pos=None):
        """Saca fotos de la grilla sin mover lo que se ve.

        Si la foto con el foco del teclado desaparece, GTK enfoca otra y desplaza la
        vista hasta ella (a veces hasta arriba de todo). Por eso primero se suelta el foco
        y después se le da a la foto que quedó en ese lugar, que ya está a la vista."""
        focus = self.vista.win.get_focus()
        had_focus = focus is not None and (focus is self.grid or focus.is_ancestor(self.grid))
        if had_focus:
            self.vista.win.set_focus(None)
        self._hold_view({self.store.get_item(p) for p in positions})
        ps = sorted(positions)
        ranges = []
        for p in ps:
            if ranges and p == ranges[-1][0] + ranges[-1][1]:
                ranges[-1][1] += 1
            else:
                ranges.append([p, 1])
        for start, count in reversed(ranges):  # de atrás hacia adelante: no se corren las posiciones
            self.store.splice(start, count, [])
        n = self.store.get_n_items()
        if had_focus and focus_pos is not None and n:
            # Se enfoca la celda que ya está dibujada en ese lugar; con scroll_to() GTK
            # reacomoda la vista un instante después.
            new = min(focus_pos - sum(1 for p in ps if p < focus_pos), n - 1)
            GLib.idle_add(self._focus_position, new)

    def _focus_position(self, pos):
        ch = self.grid.get_first_child()
        while ch:
            box = ch.get_first_child()
            li = getattr(box, "li", None)
            if li is not None and li.get_position() == pos:
                ch.grab_focus()
                break
            ch = ch.get_next_sibling()
        return False

    def update_header(self, total, analyzing, busy):
        n = self.store.get_n_items()
        size = sum(self.store.get_item(i).item.size for i in range(n))
        if self.cars:
            self.title.set_text(_("Autos: se mueven ({n})", n=n))
            self.button.set_label(_("Mover {fotos} a…", fotos=plural(n, _("foto"), _("fotos"))))
        else:
            self.title.set_text(_("El resto: a la papelera ({n})", n=n))
            self.button.set_label(_("Mandar {fotos} a la papelera…", fotos=plural(n, _("foto"), _("fotos"))))
        self.subtitle.set_text(GLib.format_size(size) if n else " ")
        self.button.set_sensitive(n > 0 and not analyzing and not busy)
        self.update_pass_button()
        if n:
            self.stack.set_visible_child_name("grid")
        else:
            if analyzing:
                self.empty.set_text(_("Analizando…"))
            elif total:
                self.empty.set_text(_("No queda ninguna") if self.cars else _("Nada para la papelera"))
            else:
                self.empty.set_text("")
            self.stack.set_visible_child_name("empty")


class Vista(ventana.Pagina):
    clave = "filtrandolavoiture"

    def __init__(self, win):
        super().__init__(win)
        self.cfg = tj.Settings.load()
        self.entries = {}          # Item -> Entry de la carpeta actual
        self.folder = None
        self.scan_recursive = False
        self.pending = self.total = self.ignored = 0
        self.errors = []
        self.busy = None           # "move" / "trash" mientras corre
        self.started = 0.0
        self.done_count = 0
        self.stopped = 0           # fotos que se sacaron de la cola con «Detener»
        self.last_dest = None
        self.resort_id = 0
        self.inhibitor = sistema.SleepInhibitor(self.app, win, self.nombre)
        self.pool = tj.Pool(self.cfg.profile, lambda it: GLib.idle_add(self._analyzed, it))

        self.construir()
        try:
            ia.model_dir()
        except FileNotFoundError as ex:
            self.set_status(_("⚠ {error}. Reinstalá el paquete catedratico-3-puertas.", error=ex))

    # --- lo que pide la suite ------------------------------------------------------------
    def abrir(self, rutas):
        self.soltar(rutas)

    def soltar(self, rutas):
        for p in rutas:
            if os.path.isdir(p):
                self.open_folder(p)
                return True
            if os.path.isfile(p):
                self.open_folder(os.path.dirname(p))
                return True
        return False

    def atajo(self, nombre):
        if nombre == "abrir":
            self.on_pick_folder(None)
        return nombre == "abrir"

    def impide_cerrar(self):
        if self.busy:
            return ("esperar", _("Esperá a que termine"),
                    _("Se están moviendo archivos o mandando a la papelera; "
                      "si se corta a la mitad podría quedar una copia sin terminar."))
        if self.pending:
            return ("preguntar", _("Todavía se están analizando fotos"),
                    _("Faltan {n}. No se movió ni se borró nada todavía.", n=self.pending))
        return None

    def al_cerrar(self):
        self.inhibitor.release()

    def restaurar(self):
        """Tras cambiar el idioma: las columnas y el avance como estaban."""
        if not self.folder:
            return
        self.subtitle.set_text(visible(self.folder))
        self.subtitle.set_visible(True)
        self.stack.set_visible_child_name("principal")
        self.regroup()
        self.open_dest_btn.set_visible(bool(self.last_dest))
        trabajando = bool(self.busy or self.pending)
        self.progress_box.set_visible(trabajando)
        self.stop_btn.set_visible(not self.busy)
        if self.pending:
            self.update_progress()
            self.set_status(_("Analizando {fotos} con esfuerzo «{perfil}»…",
                              fotos=plural(self.total, _("foto"), _("fotos")), perfil=_(self.cfg.profile)))
        elif not self.busy:
            self.set_status(_("{autos} de autos, {resto} del resto. Revisá las columnas antes de seguir.",
                              autos=self.col_cars.store.get_n_items(), resto=self.col_rest.store.get_n_items()))

    # --- interfaz ---------------------------------------------------------------------
    def construir(self):
        header = self.header = Gtk.HeaderBar()
        open_btn = Gtk.Button(tooltip_text=_("Elegir la carpeta con las fotos (Ctrl+O)"))
        content = Gtk.Box(spacing=6)
        content.append(Gtk.Image(icon_name="folder-open-symbolic"))
        content.append(Gtk.Label(label=_("Elegir carpeta…")))
        open_btn.set_child(content)
        open_btn.connect("clicked", self.on_pick_folder)
        self.acciones = Gtk.Box(css_classes=["acciones"])
        self.acciones.append(open_btn)

        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        title_box.append(Gtk.Label(label=self.nombre, css_classes=["title"]))
        self.subtitle = Gtk.Label(css_classes=["dim-label", "chico"], ellipsize=Pango.EllipsizeMode.START,
                                  max_width_chars=60, visible=False)
        title_box.append(self.subtitle)
        header.set_title_widget(title_box)

        menu = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=6, margin_end=6,
                       margin_top=6, margin_bottom=6)
        self.recursive_chk = Gtk.CheckButton(label=_("Incluir subcarpetas"), active=self.cfg.recursive)
        self.recursive_chk.connect("toggled", self.on_option)
        self.companions_chk = Gtk.CheckButton(
            label=_("Llevar junto a cada foto los archivos con su mismo nombre\n(RAW, .xmp, videos de Live Photos)"),
            active=self.cfg.companions)
        self.companions_chk.connect("toggled", self.on_option)
        menu.append(self.recursive_chk)
        menu.append(self.companions_chk)
        menu.append(Gtk.Label(label=_("Los cambios se aplican al volver a abrir la carpeta."),
                              css_classes=["dim-label", "chico"], xalign=0))
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", tooltip_text=_("Opciones"),
                                       popover=Gtk.Popover(child=menu)))

        keys = list(tj.PROFILES)
        self.profile_dd = Gtk.DropDown.new_from_strings([_(k) for k in keys])
        self.profile_dd.set_selected(keys.index(self.cfg.profile))
        self.profile_dd.set_tooltip_text(profile_help(self.cfg.profile))
        self.profile_dd.connect("notify::selected", self.on_profile)
        header.pack_end(self.profile_dd)
        header.pack_end(Gtk.Label(label=_("Esfuerzo"), css_classes=["dim-label"]))

        # Página inicial
        empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER,
                        halign=Gtk.Align.CENTER)
        empty.append(Gtk.Image(icon_name=POR_CLAVE[self.clave].app_id, pixel_size=128))
        empty.append(Gtk.Label(label=_("Elegí una carpeta con fotos"), css_classes=["vacio-titulo"]))
        empty.append(Gtk.Label(
            label=_("La IA separa las fotos de autos (por fuera, por dentro, motor, ruedas…) del resto.\n"
                  "Después elegís adónde mover las de autos y, si querés, mandás el resto a la papelera.\n"
                  "Antes de hacer nada podés revisar y corregir cada foto."),
            justify=Gtk.Justification.CENTER, css_classes=["dim-label"]))
        big = Gtk.Button(label=_("Elegir carpeta…"), css_classes=["suggested-action", "pill"],
                         halign=Gtk.Align.CENTER)
        big.connect("clicked", self.on_pick_folder)
        empty.append(big)
        empty.append(Gtk.Label(label=_("También podés arrastrar una carpeta a esta ventana."),
                               css_classes=["dim-label", "chico"]))

        # Página principal
        tools = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=8)
        tools.append(Gtk.Label(label=_("Sensibilidad")))
        tools.append(Gtk.Label(label=_("solo las claras"), css_classes=["dim-label", "chico"]))
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.05, 0.95, 0.01)
        self.scale.set_draw_value(False)
        self.scale.set_size_request(260, -1)
        self.scale.add_mark(1 - tj.DEFAULT_THRESHOLD, Gtk.PositionType.BOTTOM, None)
        self.scale.set_value(1 - self.cfg.threshold)
        self.scale.set_tooltip_text(_("Más alta: también cuenta como auto las fotos dudosas.\n"
                                    "Más baja: solo las que son claramente de autos.\n"
                                    "Las que elegiste a mano no cambian."))
        self.scale.connect("value-changed", self.on_threshold)
        tools.append(self.scale)
        tools.append(Gtk.Label(label=_("también dudosas"), css_classes=["dim-label", "chico"]))
        reset = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text=_("Volver a la sensibilidad normal"),
                           css_classes=["flat"])
        reset.connect("clicked", lambda _b: self.scale.set_value(1 - tj.DEFAULT_THRESHOLD))
        tools.append(reset)
        tools.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        tools.append(Gtk.Label(label=_("Orden")))
        self.order_dd = Gtk.DropDown.new_from_strings([_(v) for v in ORDERS.values()])
        self.order_dd.set_selected(list(ORDERS).index(self.cfg.order) if self.cfg.order in ORDERS else 0)
        self.order_dd.set_tooltip_text(_("«Dudosas primero» pone arriba las fotos en las que la IA está menos segura"))
        self.order_dd.connect("notify::selected", self.on_order)
        tools.append(self.order_dd)
        tools.append(Gtk.Label(
            label=_("Doble click o «Pasar»: cambiar de columna · Ctrl/Shift o arrastrar: elegir varias"),
            css_classes=["dim-label", "chico"], hexpand=True, xalign=1, ellipsize=Pango.EllipsizeMode.END,
            tooltip_text=_("Click: elegir una foto\n"
                         "Ctrl+click: sumar o quitar fotos · Shift+click: elegir un tramo\n"
                         "Arrastrar sobre la grilla: elegir con un recuadro · Ctrl+A: todas las de la columna\n"
                         "Doble click, Enter o el botón «Pasar» de la columna: pasarlas a la otra columna\n"
                         "Click derecho: abrir la foto")))

        self.progress = Gtk.ProgressBar(show_text=True, hexpand=True, valign=Gtk.Align.CENTER)
        self.stop_btn = Gtk.Button(label=_("Detener"), tooltip_text=_("Deja de analizar; lo que falta queda como está"))
        self.stop_btn.connect("clicked", self.on_stop)
        self.progress_box = Gtk.Box(spacing=8, margin_start=12, margin_end=12, visible=False)
        self.progress_box.append(self.progress)
        self.progress_box.append(self.stop_btn)

        self.col_cars = Column(self, True)
        self.col_rest = Column(self, False)
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL, wide_handle=True,
                          start_child=self.col_cars.box, end_child=self.col_rest.box,
                          resize_start_child=True, resize_end_child=True,
                          shrink_start_child=False, shrink_end_child=False, vexpand=True)
        paned.set_position(660)

        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        main.append(tools)
        main.append(self.progress_box)
        main.append(paned)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.stack.add_named(empty, "vacio")
        self.stack.add_named(main, "principal")

        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.open_dest_btn = Gtk.Button(label=_("Abrir carpeta de destino"), visible=False, css_classes=["flat"])
        self.open_dest_btn.connect("clicked", self.on_open_dest)
        bottom = Gtk.Box(spacing=8, margin_start=12, margin_end=12, margin_top=2, margin_bottom=6)
        bottom.append(self.status)
        bottom.append(self.open_dest_btn)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(self.stack)
        root.append(Gtk.Separator())
        root.append(bottom)
        self.poner(root)
        self.set_status(_("Elegí una carpeta para empezar."))

    def set_status(self, text, tooltip=None):
        self.status.set_text(text)
        self.status.set_tooltip_text(tooltip)

    # --- abrir una carpeta --------------------------------------------------------------
    def on_pick_folder(self, _b):
        if self.busy:
            return
        dlg = Gtk.FileDialog(title=_("Elegí la carpeta con las fotos"))
        start = self.cfg.last_src if os.path.isdir(self.cfg.last_src) else \
            GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
        if start and os.path.isdir(start):
            dlg.set_initial_folder(Gio.File.new_for_path(start))
        dlg.select_folder(self.win, None, self._folder_chosen)

    def _folder_chosen(self, dlg, res):
        try:
            f = dlg.select_folder_finish(res)
        except GLib.Error:
            return
        if f and f.get_path():
            self.open_folder(f.get_path())

    def open_folder(self, folder):
        if self.busy:
            return
        folder = os.path.abspath(folder)
        self.pool.drain()
        self.inhibitor.release()
        self.set_trabajo(None)
        self.progress_box.set_visible(False)
        self.stop_btn.set_sensitive(True)
        self.stopped = 0
        self.entries = {}
        self.col_cars.store.remove_all()
        self.col_rest.store.remove_all()
        self.folder, self.last_dest = folder, None
        self.scan_recursive = self.cfg.recursive
        self.errors, self.done_count = [], 0
        self.pending = self.total = self.ignored = 0
        self.cfg.last_src = folder
        self.cfg.save()
        self.subtitle.set_text(visible(folder))
        self.subtitle.set_visible(True)
        self.open_dest_btn.set_visible(False)
        self.stack.set_visible_child_name("principal")
        self.set_status(_("Buscando fotos…"))
        self.update_headers()
        rec, comp = self.cfg.recursive, self.cfg.companions

        def work():
            items, ignored = tj.scan(folder, rec, comp)
            GLib.idle_add(self._scanned, folder, items, ignored)

        threading.Thread(target=work, daemon=True, name="buscar").start()

    def _scanned(self, folder, items, ignored):
        if folder != self.folder:
            return
        self.entries = {it: Entry(it) for it in items}
        self.total, self.pending, self.ignored = len(items), len(items), ignored
        if not items:
            self.set_status(_("No hay fotos en esta carpeta ni en sus subcarpetas.") if self.scan_recursive
                            else _("No hay fotos en esta carpeta. ¿Probaste con «Incluir subcarpetas»?"))
            self.update_headers()
            return
        self.started = time.monotonic()
        self.inhibitor.acquire(_("{programa} está analizando fotos", programa=self.nombre))
        for it in items:
            self.pool.submit(it)
        self.progress_box.set_visible(True)
        self.update_progress()
        self.update_headers()
        self.set_status(_("Analizando {fotos} con esfuerzo «{perfil}»…",
                          fotos=plural(len(items), _("foto"), _("fotos")), perfil=_(self.cfg.profile)))

    # --- resultados de la IA --------------------------------------------------------------
    def _analyzed(self, it):
        e = self.entries.get(it)
        if e is None:
            return False  # de una carpeta anterior
        self.pending -= 1
        self.done_count += 1
        if it.error:
            self.errors.append(it)
        else:
            col = self.col_cars if it.is_car(self.cfg.threshold) else self.col_rest
            e.shown = True
            col.store.insert_sorted(e, self._compare)
        self.update_progress()
        self.update_headers()
        if self.pending == 0:
            self.analysis_finished(self.stopped)
        return False

    def update_progress(self):
        if not self.total:
            return
        done = self.total - self.pending
        self.progress.set_fraction(done / self.total)
        self.set_trabajo(_("{hechas} de {total}", hechas=done, total=self.total))
        text = _("Analizando {hechas} de {total}", hechas=done, total=self.total)
        elapsed = time.monotonic() - self.started
        if done >= 3 and elapsed > 2:
            text += _(" · faltan ~{tiempo}", tiempo=duracion(elapsed / done * self.pending))
        self.progress.set_text(text)

    def analysis_finished(self, stopped=0):
        self.inhibitor.release()
        self.set_trabajo(None)
        self.progress_box.set_visible(False)
        self.stop_btn.set_sensitive(True)
        self.update_headers()
        n_cars, n_rest = self.col_cars.store.get_n_items(), self.col_rest.store.get_n_items()
        took = duracion(time.monotonic() - self.started)
        msg = _("Listo en {tiempo}: {fotos} de autos y {resto} del resto.", tiempo=took,
                fotos=plural(n_cars, _("foto"), _("fotos")), resto=n_rest)
        if stopped:
            msg = _("Detenido: {fotos} sin analizar y no se tocan. {autos} de autos, {resto} del resto.",
                    fotos=plural(stopped, _("foto quedó"), _("fotos quedaron")), autos=n_cars, resto=n_rest)
        extra = []
        if self.errors:
            extra.append(_("⚠ {fotos} (no se tocan)", fotos=plural(
                len(self.errors), _("foto no se pudo leer"), _("fotos no se pudieron leer"))))
        if self.ignored:
            extra.append(_("{archivos} que no son fotos quedan como están",
                           archivos=plural(self.ignored, _("archivo"), _("archivos"))))
        tip = "\n".join(f"{visible(it.rel)}: {visible(it.error)}" for it in self.errors[:30]) or None
        self.set_status(" · ".join([msg + _(" Revisá las columnas antes de seguir.")] + extra), tip)
        if not stopped and not self.a_la_vista():
            note = Gio.Notification.new(_("{programa} terminó", programa=self.nombre))
            note.set_body(_("{autos} de autos, {resto} del resto. Revisalas antes de mover.",
                            autos=n_cars, resto=n_rest))
            self.app.send_notification("listo", note)

    def on_stop(self, _b):
        n = self.pool.drain()
        self.stopped += n
        self.pending -= n
        self.total -= n
        if self.pending <= 0:
            self.pending = 0
            self.analysis_finished(self.stopped)
        else:  # las que están en curso terminan solas y la última cierra el análisis
            self.stop_btn.set_sensitive(False)
            self.set_status(_("Terminando las fotos en curso…"))

    def on_profile(self, dd, _p):
        name = list(tj.PROFILES)[dd.get_selected()]
        dd.set_tooltip_text(profile_help(name))
        self.cfg.profile = name
        self.cfg.save()
        self.pool.set_profile(name)
        if self.pending:
            self.set_status(_("Esfuerzo «{perfil}»: se aplica desde la próxima foto.", perfil=_(name)))

    def on_option(self, _chk):
        self.cfg.recursive = self.recursive_chk.get_active()
        self.cfg.companions = self.companions_chk.get_active()
        self.cfg.save()

    # --- columnas -------------------------------------------------------------------------
    def _sort_key(self, e):
        it = e.item
        if self.cfg.order == "dudosas":
            return (it.manual is not None, abs((it.prob or 0) - self.cfg.threshold), it.key)
        return (False, 0.0, it.key)

    def _compare(self, a, b, *_):
        ka, kb = self._sort_key(a), self._sort_key(b)
        return (ka > kb) - (ka < kb)

    def update_headers(self):
        analyzing = self.pending > 0
        self.col_cars.update_header(self.total, analyzing, self.busy)
        self.col_rest.update_header(self.total, analyzing, self.busy)

    def move_selected(self, col, focus_pos=None):
        """Pasa las fotos seleccionadas de `col` a la otra columna."""
        positions = col.selected_positions()
        if self.busy or not positions:
            return
        entries = [col.store.get_item(p) for p in positions]
        to_car = not col.cars
        dst = self.col_cars if to_car else self.col_rest
        th = self.cfg.threshold
        for e in entries:
            ai = (e.item.prob or 0) >= th
            e.item.manual = None if to_car == ai else to_car  # si coincide con la IA, ya no es "a mano"
        col.remove_positions(positions, focus_pos)
        for e in entries:
            dst.store.insert_sorted(e, self._compare)
        self.update_headers()

    def regroup(self):
        """Vuelve a repartir todo (al cambiar la sensibilidad o el orden)."""
        cars, rest = [], []
        for it, e in self.entries.items():
            if not e.shown or it.done:   # las recién analizadas las agrega _analyzed
                continue
            (cars if it.is_car(self.cfg.threshold) else rest).append(e)
        cars.sort(key=self._sort_key)
        rest.sort(key=self._sort_key)
        for col, lst in ((self.col_cars, cars), (self.col_rest, rest)):
            col.store.splice(0, col.store.get_n_items(), lst)
            if lst:  # si no, la grilla conserva el scroll y la primera fila queda oculta
                col.grid.scroll_to(0, Gtk.ListScrollFlags.NONE, None)
        self.update_headers()

    def on_threshold(self, scale):
        self.cfg.threshold = round(1 - scale.get_value(), 2)
        if self.resort_id:
            GLib.source_remove(self.resort_id)
        self.resort_id = GLib.timeout_add(120, self._threshold_settled)

    def _threshold_settled(self):
        self.resort_id = 0
        self.cfg.save()
        if not self.busy:
            self.regroup()
        return False

    def on_order(self, dd, _p):
        self.cfg.order = list(ORDERS)[dd.get_selected()]
        self.cfg.save()
        if not self.busy:
            self.regroup()

    def column_items(self, col):
        return [col.store.get_item(i).item for i in range(col.store.get_n_items())]

    # --- mover y papelera ------------------------------------------------------------------
    def on_move(self, _b):
        dlg = Gtk.FileDialog(title=_("¿Adónde movemos las fotos de autos?"), accept_label=_("Mover acá"))
        start = self.cfg.last_dest if os.path.isdir(self.cfg.last_dest) else os.path.dirname(self.folder)
        if start and os.path.isdir(start):
            dlg.set_initial_folder(Gio.File.new_for_path(start))
        dlg.select_folder(self.win, None, self._dest_chosen)

    def _dest_chosen(self, dlg, res):
        try:
            f = dlg.select_folder_finish(res)
        except GLib.Error:
            return
        dest = f.get_path() if f else None
        if not dest:
            return
        if os.path.realpath(dest) == os.path.realpath(self.folder):
            self.set_status(_("Esa es la misma carpeta donde ya están las fotos: elegí otra."))
            return
        self.cfg.last_dest = dest
        self.cfg.save()
        self.last_dest = dest
        self.start_batch("move", self.column_items(self.col_cars), dest)

    def on_trash(self, _b):
        items = self.column_items(self.col_rest)
        extra = sum(len(it.companions) for it in items)
        size = GLib.format_size(sum(it.size for it in items))
        detail = _("Son las {n} de la columna derecha ({peso})", n=len(items), peso=size)
        if extra:
            detail += _(", más {archivos} con su mismo nombre (RAW, .xmp…)",
                        archivos=plural(extra, _("archivo"), _("archivos")))
        detail += _(".\nSe pueden recuperar desde la Papelera mientras no la vacíes.")
        dlg = Gtk.AlertDialog(message=_("¿Mandar {fotos} a la papelera?",
                                        fotos=plural(len(items), _("foto"), _("fotos"))),
                              detail=detail, buttons=[_("Cancelar"), _("Mandar a la papelera")],
                              cancel_button=0, default_button=0)
        dlg.choose(self.win, None, self._trash_answer, items)

    def _trash_answer(self, dlg, res, items):
        try:
            if dlg.choose_finish(res) != 1:
                return
        except GLib.Error:
            return
        self.start_batch("trash", items)

    def start_batch(self, kind, items, dest=None):
        self.busy = kind
        self.inhibitor.acquire(_("{programa} está moviendo archivos", programa=self.nombre))
        self.set_trabajo(_("Moviendo…") if kind == "move" else _("Mandando a la papelera…"))
        self.update_headers()
        self.progress.set_fraction(0)
        self.progress.set_text(_("Moviendo…") if kind == "move" else _("Mandando a la papelera…"))
        self.stop_btn.set_visible(False)
        self.progress_box.set_visible(True)
        tj.run_batch(kind, items,
                     lambda i, n: GLib.idle_add(self._batch_progress, kind, i, n),
                     lambda k, ok, errs: GLib.idle_add(self._batch_done, k, ok, errs, dest),
                     dest=dest, keep_subfolders=self.scan_recursive)

    def _batch_progress(self, kind, i, n):
        self.progress.set_fraction(i / n)
        self.progress.set_text(_("Moviendo: {i} de {n}", i=i, n=n) if kind == "move"
                               else _("A la papelera: {i} de {n}", i=i, n=n))
        return False

    def _batch_done(self, kind, ok, errors, dest):
        self.busy = None
        self.inhibitor.release()
        self.set_trabajo(None)
        self.progress_box.set_visible(False)
        self.stop_btn.set_visible(True)
        col = self.col_cars if kind == "move" else self.col_rest
        gone = set(ok)
        keep = [col.store.get_item(i) for i in range(col.store.get_n_items())
                if col.store.get_item(i).item not in gone]
        col.store.splice(0, col.store.get_n_items(), keep)
        for it in ok:
            self.entries.pop(it, None)
        self.update_headers()
        if kind == "move":
            msg = _("{fotos} a {carpeta}.", carpeta=dest,
                    fotos=plural(len(ok), _("foto movida"), _("fotos movidas")))
            self.open_dest_btn.set_visible(bool(ok))
        else:
            msg = _("{fotos} en la papelera (se pueden recuperar desde ahí).",
                    fotos=plural(len(ok), _("foto"), _("fotos")))
        tip = None
        if errors:
            reasons = {m for _it, m in errors}
            why = f" ({next(iter(reasons))})" if len(reasons) == 1 else ""
            msg += _(" ⚠ {cuantas}{motivo}: quedan en la columna.", motivo=why,
                     cuantas=plural(len(errors), _("no se pudo"), _("no se pudieron")))
            tip = "\n".join(f"{visible(it.rel)}: {visible(m)}" for it, m in errors[:30])
        if not self.col_cars.store.get_n_items() and not self.col_rest.store.get_n_items():
            msg += _(" Ya no quedan fotos por ordenar.")
        self.set_status(msg, tip)
        return False

    def on_open_dest(self, _b):
        if self.last_dest:
            Gtk.FileLauncher(file=Gio.File.new_for_path(self.last_dest)).launch(self.win, None, None)


def cli(args):
    """Solo lista: no mueve ni borra nada."""
    items, ignored = tj.scan(os.path.abspath(args.listar), args.recursivo, True)
    if not items:
        print(_("No hay fotos."))
        return 1
    p = tj.PROFILES[args.esfuerzo]
    print(_("{n} fotos · esfuerzo «{perfil}»: {fotos} a la vez × {hilos} hilo(s)", n=len(items),
            perfil=_(args.esfuerzo), fotos=p["workers"], hilos=p["threads"]), flush=True)
    done, count, t0 = threading.Event(), [0], time.monotonic()
    lock = threading.Lock()

    def post(it):
        with lock:
            count[0] += 1
            if it.error:
                print(f"ERROR  {visible(it.rel)}: {visible(it.error)}", flush=True)
            else:
                print(f"{_('AUTO ') if it.prob >= args.umbral else _('resto')} {it.prob * 100:5.1f}%  {visible(it.rel)}", flush=True)
            if count[0] == len(items):
                done.set()

    pool = tj.Pool(args.esfuerzo, post)
    for it in items:
        pool.submit(it)
    done.wait()
    dt = time.monotonic() - t0
    cars = sum(1 for it in items if not it.error and it.prob >= args.umbral)
    print(_("{autos} de autos, {resto} del resto, {ignorados} archivos ignorados. {tiempo} ({ritmo:.1f} fotos/s).",
            autos=cars, resto=len(items) - cars, ignorados=ignored, tiempo=duracion(dt), ritmo=len(items) / dt))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="filtrando-la-voiture", description=_("Separa las fotos de autos del resto."))
    ap.add_argument("carpeta", nargs="?", help=_("carpeta a abrir"))
    ap.add_argument("--listar", metavar="CARPETA", help=_("solo mostrar qué es auto y qué no, en la terminal"))
    ap.add_argument("--recursivo", action="store_true", help=_("incluir subcarpetas (con --listar)"))
    ap.add_argument("--esfuerzo", choices=list(tj.PROFILES), default="Normal")
    ap.add_argument("--umbral", type=float, default=tj.DEFAULT_THRESHOLD, help=_("0-1 (con --listar)"))
    args = ap.parse_args()
    if args.listar:
        return cli(args)
    return ventana.ejecutar("filtrandolavoiture", [os.path.abspath(args.carpeta)] if args.carpeta else [])


if __name__ == "__main__":
    sys.exit(main())
