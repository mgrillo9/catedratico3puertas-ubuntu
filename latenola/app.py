"""Late, Nola (suite Catedrático 3 Puertas): muestra los archivos que se llaman igual
dentro de una carpeta, por ejemplo después de repetir copias de seguridad, y permite
mandar a la papelera las copias idénticas de más (siempre queda una de cada contenido). Su
página en la ventana de la suite y el modo terminal."""

import argparse
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, Pango

from catedratico import equipo, sistema, ventana
from catedratico.idioma import N_, _, fecha, plural, visible
from catedratico.programas import POR_CLAVE

from . import buscar

ORDERS = {"nombre": N_("Por nombre"), "copias": N_("Más copias primero"), "espacio": N_("Más espacio primero")}



_icons = {}


def file_icon(path):
    """Ícono genérico por tipo («image-x-generic-symbolic»…), uno por extensión."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in _icons:
        ctype, _uncertain = Gio.content_type_guess(path, None)
        _icons[ext] = (Gio.content_type_get_generic_icon_name(ctype) or "text-x-generic") + "-symbolic"
    return _icons[ext]


class Row(GObject.Object):
    """Una fila: la cabecera de un grupo (file=None) o una de sus copias. Emite «changed»
    cuando cambia algo que se muestra, y la celda que la dibuja se actualiza."""
    __gtype_name__ = "LateNolaRow"
    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, group, file=None):
        super().__init__()
        self.group, self.file = group, file


class Vista(ventana.Pagina):
    clave = "latenola"

    def __init__(self, win):
        super().__init__(win)
        self.cfg = buscar.Settings.load()
        if self.cfg.mode not in buscar.MODES:
            self.cfg.mode = "subcarpetas"
        self.folder = None
        self.groups = []
        self.total = 0
        self.gen = 0               # cambia al abrir otra carpeta: los hilos viejos se retiran
        self.rows_of = {}          # grupo -> sus filas (cabecera y copias)
        self.to_compare = self.compared = 0
        self.started = 0.0
        self.prefer = None         # carpeta cuyas copias se conservan primero
        self.busy = False          # mandando a la papelera
        self.scanning = False      # recorriendo la carpeta (todavía no hay lista)
        self.cleaned = False       # se tiraron todas las repetidas que había

        self.construir()

    # --- lo que pide la suite --------------------------------------------------------------
    def abrir(self, rutas):
        self.soltar(rutas)

    def soltar(self, rutas):
        carpeta = next((p for p in rutas if os.path.isdir(p)), None)
        if carpeta:
            self.open_folder(carpeta)
        return carpeta is not None

    def atajo(self, nombre):
        if nombre == "abrir":
            self.on_pick_folder(None)
        elif nombre == "buscar" and self.folder:
            self.search.grab_focus()
        else:
            return False
        return True

    def impide_cerrar(self):
        if self.busy:
            return ("esperar", _("Esperá a que termine"), _("Se están mandando copias a la papelera."))
        return None

    def al_cerrar(self):
        self.gen += 1   # los hilos que estén comparando se retiran

    def restaurar(self):
        """Tras cambiar el idioma: la lista, las tildes, el filtro y el avance como estaban."""
        if not self.folder:
            return
        self.subtitle.set_text(visible(self.folder))
        self.subtitle.set_visible(True)
        self.stack.set_visible_child_name("principal")
        self.search.set_text(self.search_text)
        self.rebuild()
        if self.scanning:
            self.none_label.set_text(_("Buscando…"))
            self.set_status(_("Buscando archivos con el mismo nombre…"))
            self.progress.set_visible(True)
        else:
            self.none_label.set_text(self._empty_text())
            self.update_status()
            self.progress.set_visible(self.busy or self.compared < self.to_compare)
        self.update_actions()

    # --- interfaz -----------------------------------------------------------------------
    def construir(self):
        self.search_text = self.search.get_text() if hasattr(self, "search") else ""
        header = self.header = Gtk.HeaderBar()
        open_btn = Gtk.Button(tooltip_text=_("Elegir la carpeta donde buscar (Ctrl+O)"))
        content = Gtk.Box(spacing=6)
        content.append(Gtk.Image(icon_name="folder-open-symbolic"))
        content.append(Gtk.Label(label=_("Elegir carpeta…")))
        open_btn.set_child(content)
        open_btn.connect("clicked", self.on_pick_folder)
        self.acciones = Gtk.Box(css_classes=["acciones"])
        self.acciones.append(open_btn)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        titles.append(Gtk.Label(label=self.nombre, css_classes=["title"]))
        self.subtitle = Gtk.Label(css_classes=["dim-label", "chico"], ellipsize=Pango.EllipsizeMode.START,
                                  max_width_chars=60, visible=False)
        titles.append(self.subtitle)
        header.set_title_widget(titles)

        # Página inicial
        empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, valign=Gtk.Align.CENTER,
                        halign=Gtk.Align.CENTER)
        empty.append(Gtk.Image(icon_name=POR_CLAVE[self.clave].app_id, pixel_size=128))
        empty.append(Gtk.Label(label=_("¿Qué archivos están repetidos?"), css_classes=["vacio-titulo"]))
        empty.append(Gtk.Label(
            label=_("Elegí una carpeta y se buscan, en ella y en todas sus subcarpetas, los archivos\n"
                  "que se llaman igual. Para cada uno vas a ver dónde está cada copia y si son\n"
                  "idénticas o versiones distintas. Si querés, después mandás a la papelera las copias\n"
                  "que sobran, por ejemplo las sueltas que ya ordenaste en subcarpetas.\n"
                  "Siempre queda al menos una de cada contenido."),
            justify=Gtk.Justification.CENTER, css_classes=["dim-label"]))
        big = Gtk.Button(label=_("Elegir carpeta…"), css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER)
        big.connect("clicked", self.on_pick_folder)
        empty.append(big)
        empty.append(Gtk.Label(label=_("También podés arrastrar una carpeta a esta ventana."),
                               css_classes=["dim-label", "chico"]))

        # Página de resultados
        tools = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=8, margin_bottom=4)
        self.search = Gtk.SearchEntry(placeholder_text=_("Buscar por nombre…"), width_chars=28)
        self.search.connect("search-changed", lambda *_: self.filter.changed(Gtk.FilterChange.DIFFERENT))
        tools.append(self.search)
        tools.append(Gtk.Label(label=_("Orden")))
        keys = list(ORDERS)
        self.order_dd = Gtk.DropDown.new_from_strings([_(v) for v in ORDERS.values()])
        self.order_dd.set_selected(keys.index(self.cfg.order) if self.cfg.order in ORDERS else 0)
        self.order_dd.connect("notify::selected", self.on_order)
        tools.append(self.order_dd)
        tools.append(Gtk.Label(
            label=_("Tildada: va a la papelera · Doble click: abrir · Click derecho: mostrar en su carpeta"),
            css_classes=["dim-label", "chico"], hexpand=True, xalign=1, ellipsize=Pango.EllipsizeMode.END))

        self.store = Gio.ListStore(item_type=Row)
        self.filter = Gtk.CustomFilter.new(self._matches)
        filtered = Gtk.FilterListModel(model=self.store, filter=self.filter)
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._setup)
        factory.connect("bind", self._bind)
        factory.connect("unbind", self._unbind)
        self.list = Gtk.ListView(model=Gtk.SingleSelection(model=filtered, autoselect=False, can_unselect=True),
                                 factory=factory)
        self.list.connect("activate", self._activated)
        scroller = Gtk.ScrolledWindow(child=self.list, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.none_label = Gtk.Label(css_classes=["dim-label"], vexpand=True, wrap=True,
                                    justify=Gtk.Justification.CENTER)
        self.results = Gtk.Stack()
        self.results.add_named(scroller, "lista")
        self.results.add_named(self.none_label, "nada")

        # Acciones sobre las copias de más
        actions = Gtk.ActionBar()
        actions.pack_start(Gtk.Label(label=_("A la papelera:")))
        modes = list(buscar.MODES)
        self.mode_dd = Gtk.DropDown.new_from_strings([_(v) for v in buscar.MODES.values()])
        self.mode_dd.set_selected(modes.index(self.cfg.mode))
        self.mode_dd.set_tooltip_text(_(buscar.MODE_HELP[self.cfg.mode]))
        self.mode_dd.connect("notify::selected", self.on_mode)
        actions.pack_start(self.mode_dd)
        self.mark_btn = Gtk.Button(label=_("Volver a marcar"), css_classes=["flat"],
                                   tooltip_text=_("Tilda de nuevo según el criterio elegido (deshace los cambios a mano)"))
        self.mark_btn.connect("clicked", self.on_mark_all)
        self.unmark_btn = Gtk.Button(label=_("Desmarcar todas"), css_classes=["flat"])
        self.unmark_btn.connect("clicked", self.on_unmark_all)
        actions.pack_start(self.mark_btn)
        actions.pack_start(self.unmark_btn)
        actions.pack_start(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        self.prefer_btn = Gtk.Button(css_classes=["flat"],
                                     tooltip_text=_("De cada archivo se conserva la copia que esté en esa carpeta.\n"
                                                  "Si no hay ninguna ahí: la de ruta más corta y, si empatan, la más antigua."))
        self.prefer_label = Gtk.Label(label=_("Preferir una carpeta…"), ellipsize=Pango.EllipsizeMode.MIDDLE,
                                      width_chars=12, max_width_chars=36)
        self.prefer_btn.set_child(self.prefer_label)
        self.prefer_btn.connect("clicked", self.on_prefer)
        self.prefer_clear = Gtk.Button(icon_name="edit-clear-symbolic", css_classes=["flat"], visible=False,
                                       tooltip_text=_("Volver a la regla automática"))
        self.prefer_clear.connect("clicked", self.on_clear_prefer)
        actions.pack_start(self.prefer_btn)
        actions.pack_start(self.prefer_clear)
        self.trash_btn = Gtk.Button(label=_("Mandar a la papelera…"), css_classes=["destructive-action"], sensitive=False)
        self.trash_btn.connect("clicked", self.on_trash)
        actions.pack_end(self.trash_btn)
        self.actions = actions

        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        main.append(tools)
        main.append(self.results)
        main.append(actions)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.stack.add_named(empty, "vacio")
        self.stack.add_named(main, "principal")

        self.progress = Gtk.ProgressBar(valign=Gtk.Align.CENTER, visible=False, width_request=180)
        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END,
                                label=_("Elegí una carpeta para empezar."))
        bottom = Gtk.Box(spacing=10, margin_start=12, margin_end=12, margin_top=4, margin_bottom=6)
        bottom.append(self.status)
        bottom.append(self.progress)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.append(self.stack)
        root.append(Gtk.Separator())
        root.append(bottom)
        self.poner(root)
        self.update_actions()

    def set_status(self, text, tooltip=None):
        self.status.set_text(text)
        self.status.set_tooltip_text(tooltip)

    def _setup(self, _f, li):
        check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        check.connect("toggled", self._check_toggled, li)
        icon = Gtk.Image()
        name = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.MIDDLE, css_classes=["nombre"])
        badge = Gtk.Label()
        size = Gtk.Label(xalign=1, width_chars=10, css_classes=["chico"])
        date = Gtk.Label(xalign=1, width_chars=16, css_classes=["chico", "dim-label"])
        box = Gtk.Box(spacing=10, margin_start=10, margin_end=10, margin_top=3, margin_bottom=3)
        for w in (check, icon, name, badge, size, date):
            box.append(w)
        click = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
        click.connect("released", self._right_clicked, li)
        box.add_controller(click)
        box.parts = (check, icon, name, badge, size, date)
        box.binding = False
        box.row = box.handler = None
        li.set_child(box)

    def _bind(self, _f, li):
        row, box = li.get_item(), li.get_child()
        box.row = row
        box.handler = row.connect("changed", lambda r: self._fill(box, r))
        self._fill(box, row)

    def _unbind(self, _f, li):
        box = li.get_child()
        if box.row is not None and box.handler:
            box.row.disconnect(box.handler)
        box.row = box.handler = None

    def _fill(self, box, row):
        check, icon, name, badge, size, date = box.parts
        g, f = row.group, row.file
        box.binding = True  # que poner la casilla no cuente como un click
        if f is None:  # cabecera del grupo
            box.set_css_classes(["grupo"])
            check.set_visible(False)
            icon.set_from_icon_name("edit-copy-symbolic")
            name.set_text(visible(g.name))
            badge.set_text(buscar.describe(g))
            badge.set_css_classes(["estado", g.state])
            size.set_text(GLib.format_size(g.size))
            date.set_text("")
            tip = {"iguales": _("Todas las copias tienen exactamente el mismo contenido."),
                   "distintas": _("Se llaman igual pero cada una tiene un contenido distinto."),
                   "mezcla": _("Algunas copias son iguales entre sí: la letra indica cuáles."),
                   "pendiente": _("Comparando el contenido de las copias…")}[g.state]
            if g.wasted:
                tip += _("\nLas copias idénticas de más ocupan {peso}.", peso=GLib.format_size(g.wasted))
            box.set_tooltip_text(tip)
        else:
            can = buscar.markable(g, f)
            box.set_css_classes(["copia", "marcada"] if f.trash else ["copia"])
            check.set_visible(True)
            check.set_active(f.trash)
            check.set_sensitive(can and not self.busy)
            check.set_tooltip_text(_("Tildada: va a la papelera") if can else
                                   _("Tiene un contenido que no se repite: no se puede mandar a la papelera"))
            icon.set_from_icon_name(file_icon(f.path))
            folder = os.path.relpath(os.path.dirname(f.path), self.folder)
            name.set_text(_("(suelta, arriba)") if folder == "." else visible(folder) + os.sep)
            parts, css = [], ["chico"]
            if f.error:
                parts, css = [_("no se pudo leer")], ["chico", "distintas"]
            else:
                if g.state == "mezcla":
                    parts.append(_("versión {letra}", letra=f.version))
                    css.append("version")
                if can:
                    parts.append(_("a la papelera") if f.trash else _("se conserva"))
                    css = ["chico", "papelera" if f.trash else "conserva"]
            badge.set_text(" · ".join(parts))
            badge.set_css_classes(css)
            size.set_text(GLib.format_size(f.size))
            date.set_text(fecha(f.mtime))
            box.set_tooltip_text(visible(f.path) + (f"\n⚠ {f.error}" if f.error else ""))
        box.binding = False

    def _matches(self, row):
        text = self.search.get_text().strip().casefold()
        return not text or text in row.group.key

    def _activated(self, lv, pos):
        row = lv.get_model().get_item(pos)
        if row is not None and row.file is not None:
            Gtk.FileLauncher(file=Gio.File.new_for_path(row.file.path)).launch(self.win, None, None)

    def _right_clicked(self, _g, _n, _x, _y, li):
        row = li.get_item()
        if row is not None and row.file is not None:
            Gtk.FileLauncher(file=Gio.File.new_for_path(row.file.path)).open_containing_folder(self.win, None, None)

    def _check_toggled(self, check, li):
        box = li.get_child()
        row = li.get_item()
        if box is None or box.binding or row is None or row.file is None:
            return
        g, f = row.group, row.file
        want = check.get_active()
        if want == f.trash:
            return
        if self.busy or not buscar.set_trash(g, f, want):
            self.set_status(_("De cada contenido tiene que quedar al menos una copia: "
                            "para tirar esta, primero destildá otra igual."))
        GLib.idle_add(self.refresh_group, g)  # vuelve a dibujar las casillas y la cabecera

    def refresh_group(self, g):
        for r in self.rows_of.get(g, ()):
            r.emit("changed")
        self.update_actions()
        return False

    def refresh_all(self):
        for rows in self.rows_of.values():
            for r in rows:
                r.emit("changed")
        self.update_actions()

    def update_actions(self):
        ready = bool(self.groups) and self.compared >= self.to_compare and not self.busy
        marked = buscar.marked(self.groups)
        freed = buscar.freed(self.groups)
        self.trash_btn.set_label(_("Mandar {copias} a la papelera… ({peso})", peso=GLib.format_size(freed),
                                   copias=plural(len(marked), _("copia"), _("copias")))
                                 if marked else _("Mandar a la papelera…"))
        self.trash_btn.set_sensitive(ready and bool(marked))
        for b in (self.mark_btn, self.unmark_btn, self.prefer_btn, self.prefer_clear):
            b.set_sensitive(ready)
        if self.prefer:
            self.prefer_label.set_text(_("Se conservan: ") + visible(
                sistema.ruta_relativa(self.prefer, self.folder) if self.folder else self.prefer))
        else:
            self.prefer_label.set_text(_("Preferir una carpeta…"))
        one = self.cfg.mode == "una"  # la carpeta preferida solo cuenta al dejar una sola copia
        self.prefer_btn.set_visible(one)
        self.prefer_clear.set_visible(one and bool(self.prefer))

    # --- marcar ---------------------------------------------------------------------------
    def on_mark_all(self, _b):
        for g in self.groups:
            buscar.auto_mark(g, self.folder, self.cfg.mode, self.prefer)
        self.refresh_all()
        n = plural(len(buscar.marked(self.groups)), _("copia tildada"), _("copias tildadas"))
        if self.cfg.mode == "subcarpetas":
            self.set_status(_("{copias}: las sueltas de arriba que también están en una subcarpeta. "
                              "Las de subcarpetas se conservan todas.", copias=n))
        else:
            self.set_status(_("{copias}: de cada contenido queda una sola copia.", copias=n))

    def on_mode(self, dd, _p):
        self.cfg.mode = list(buscar.MODES)[dd.get_selected()]
        self.cfg.save()
        dd.set_tooltip_text(_(buscar.MODE_HELP[self.cfg.mode]))
        if self.groups and not self.busy:
            self.on_mark_all(None)
        self.update_actions()

    def on_unmark_all(self, _b):
        for g in self.groups:
            for f in g.files:
                f.trash = False
        self.refresh_all()
        self.set_status(_("No hay nada marcado para la papelera."))

    def on_prefer(self, _b):
        dlg = Gtk.FileDialog(title=_("¿De qué carpeta se conservan las copias?"), accept_label=_("Conservar estas"))
        dlg.set_initial_folder(Gio.File.new_for_path(self.prefer or self.folder))
        dlg.select_folder(self.win, None, self._prefer_chosen)

    def _prefer_chosen(self, dlg, res):
        try:
            f = dlg.select_folder_finish(res)
        except GLib.Error:
            return
        if f and f.get_path():
            self.prefer = f.get_path()
            self.on_mark_all(None)
            self.set_status(_("Se conservan primero las copias de «{carpeta}»; se volvieron a marcar todas.",
                              carpeta=sistema.ruta_relativa(self.prefer, self.folder)))

    def on_clear_prefer(self, _b):
        self.prefer = None
        self.on_mark_all(None)
        self.set_status(_("Se conserva la copia de ruta más corta (y, si empatan, la más antigua)."))

    # --- papelera ---------------------------------------------------------------------------
    def on_trash(self, _b):
        marked = buscar.marked(self.groups)
        if not marked:
            return
        names = len({g for g, _f in marked})
        dlg = Gtk.AlertDialog(
            message=_("¿Mandar {copias} a la papelera?", copias=plural(len(marked), _("copia"), _("copias"))),
            detail=_("Son copias idénticas de más de {archivos}: de cada contenido queda al menos una copia. "
                     "Se liberan {peso}.\nSe pueden recuperar desde la Papelera mientras no la vacíes.",
                     archivos=plural(names, _("archivo"), _("archivos")),
                     peso=GLib.format_size(buscar.freed(self.groups))),
            buttons=[_("Cancelar"), _("Mandar a la papelera")], cancel_button=0, default_button=0)
        dlg.choose(self.win, None, self._trash_answer, marked)

    def _trash_answer(self, dlg, res, marked):
        try:
            if dlg.choose_finish(res) != 1:
                return
        except GLib.Error:
            return
        freed = buscar.freed(self.groups)
        self.busy = True
        self.set_trabajo(_("Mandando a la papelera…"))
        self.refresh_all()
        self.progress.set_visible(True)
        self.progress.set_fraction(0)
        gen = self.gen

        def work():
            ok, errors = [], []
            for i, (g, f) in enumerate(marked):
                try:
                    buscar.trash_file(g, f)
                    ok.append((g, f))
                except Exception as ex:
                    errors.append((g, f, getattr(ex, "message", None) or str(ex)))
                if i % 10 == 0 or i == len(marked) - 1:
                    GLib.idle_add(lambda k=i: self.progress.set_fraction((k + 1) / len(marked)))
            GLib.idle_add(self._trash_done, gen, ok, errors, freed)

        threading.Thread(target=work, daemon=True, name="papelera").start()

    def _trash_done(self, gen, ok, errors, freed):
        self.busy = False
        self.set_trabajo(None)
        self.progress.set_visible(False)
        if gen != self.gen:
            return False
        gone = {}
        for g, f in ok:
            gone.setdefault(g, []).append(f)
        self.groups = [g for g in self.groups if g not in gone or buscar.drop_files(g, gone[g])]
        for g in self.groups:  # lo que no se pudo tirar queda sin marcar
            for f in g.files:
                f.trash = False
        self.total -= len(ok)
        self.rebuild()
        self.update_actions()
        msg = _("{copias} en la papelera (se liberaron cerca de {peso}; se pueden recuperar desde ahí).",
                copias=plural(len(ok), _("copia"), _("copias")), peso=GLib.format_size(freed))
        tip = None
        if errors:
            reasons = {m for _g, _f, m in errors}
            why = f" ({next(iter(reasons))})" if len(reasons) == 1 else ""
            msg += f" ⚠ {plural(len(errors), _('no se pudo'), _('no se pudieron'))}{why}."
            tip = "\n".join(f"{visible(os.path.relpath(f.path, self.folder))}: {visible(m)}" for _g, f, m in errors[:30])
        if not self.groups:
            self.cleaned = True
            self.none_label.set_text(self._empty_text())
        self.set_status(msg, tip)
        return False

    # --- abrir carpeta y buscar -----------------------------------------------------------
    def on_pick_folder(self, _b):
        if self.busy:
            return
        dlg = Gtk.FileDialog(title=_("¿Dónde busco archivos repetidos?"))
        start = self.cfg.last_folder if os.path.isdir(self.cfg.last_folder) else GLib.get_home_dir()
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
        self.gen += 1
        gen = self.gen
        self.folder = folder
        self.prefer = None
        self.cfg.last_folder = folder
        self.cfg.save()
        self.groups, self.rows_of = [], {}
        self.to_compare = self.compared = 0
        self.store.remove_all()
        self.subtitle.set_text(visible(folder))
        self.subtitle.set_visible(True)
        self.stack.set_visible_child_name("principal")
        self.results.set_visible_child_name("nada")
        self.none_label.set_text(_("Buscando…"))
        self.set_status(_("Buscando archivos con el mismo nombre…"))
        self.update_actions()
        self.scanning, self.cleaned = True, False
        self.set_trabajo(_("Buscando…"))
        self.progress.set_visible(True)
        self.progress.set_fraction(0)
        pulse = GLib.timeout_add(120, lambda: self.gen == gen and self.to_compare == 0 and
                                 (self.progress.pulse() or True))
        self.started = time.monotonic()

        def work():
            sistema.lower_thread_priority(10, idle_io=True)
            groups, total = buscar.scan(folder, lambda: self.gen != gen)
            if groups is None:
                return
            GLib.idle_add(self._scanned, gen, groups, total, pulse)
            pending = [g for g in groups if g.state == "pendiente"]

            def compare(g):
                if self.gen != gen:
                    return
                try:
                    buscar.compare(g, lambda: self.gen != gen)
                except InterruptedError:
                    return
                GLib.idle_add(self._compared, gen, g)

            # En un SSD, varios archivos a la vez; en un disco de platos, de a uno.
            with ThreadPoolExecutor(equipo.lectores(equipo.actual(), folder), "comparar",
                                    lambda: sistema.lower_thread_priority(10, idle_io=True)) as hilos:
                list(hilos.map(compare, self._sorted(pending)))

        threading.Thread(target=work, daemon=True, name="buscar").start()

    def _scanned(self, gen, groups, total, pulse):
        if gen != self.gen:
            return False
        GLib.source_remove(pulse)
        self.scanning = False
        self.groups, self.total = groups, total
        self.to_compare = sum(1 for g in groups if g.state == "pendiente")
        self.compared = 0
        self.rebuild()
        if not groups:
            self.none_label.set_text(self._empty_text())
            self.progress.set_visible(False)
        self.update_status()
        self.update_actions()
        return False

    def _empty_text(self):
        if self.cleaned:
            return _("Ya no quedan archivos con el mismo nombre.")
        return _("No hay archivos con el mismo nombre\nentre los {total} de esta carpeta y sus subcarpetas.",
                 total=self.total)

    def _compared(self, gen, g):
        if gen != self.gen:
            return False
        self.compared += 1
        buscar.auto_mark(g, self.folder, self.cfg.mode, self.prefer)  # quedan tildadas las copias de más
        self.refresh_group(g)
        self.update_status()
        return False

    def update_status(self):
        n_files = sum(len(g.files) for g in self.groups)
        if self.compared < self.to_compare:
            self.progress.set_visible(True)
            self.progress.set_fraction(self.compared / self.to_compare)
            self.set_status(_("{nombres} en {archivos} archivos. Comparando contenidos: {hechos} de {total}…",
                              nombres=plural(len(self.groups), _("nombre repetido"), _("nombres repetidos")),
                              archivos=n_files, hechos=self.compared, total=self.to_compare))
            self.set_trabajo(_("{hechas} de {total}", hechas=self.compared, total=self.to_compare))
            return
        if not self.busy:
            self.set_trabajo(None)
        self.progress.set_visible(False)
        self.update_actions()
        if not self.groups:
            self.set_status(_("Listo: ningún nombre repetido entre {total} archivos.", total=self.total))
            return
        wasted = sum(g.wasted for g in self.groups)
        same = sum(1 for g in self.groups if g.state == "iguales")
        self.set_status(_("{nombres} en {archivos} archivos (de {total} revisados) · {iguales} con todas las "
                          "copias idénticas · las copias idénticas de más ocupan {peso}.",
                          nombres=plural(len(self.groups), _("nombre repetido"), _("nombres repetidos")),
                          archivos=n_files, total=self.total, iguales=same, peso=GLib.format_size(wasted)))

    def _sorted(self, groups):
        order = self.cfg.order
        if order == "copias":
            return sorted(groups, key=lambda g: (-len(g.files), g.key))
        if order == "espacio":
            return sorted(groups, key=lambda g: (-(g.wasted or g.size - max(f.size for f in g.files)), g.key))
        return sorted(groups, key=lambda g: g.key)

    def rebuild(self):
        rows, self.rows_of = [], {}
        for g in self._sorted(self.groups):
            mine = [Row(g)] + [Row(g, f) for f in g.files]
            self.rows_of[g] = mine
            rows.extend(mine)
        self.store.splice(0, self.store.get_n_items(), rows)
        self.results.set_visible_child_name("lista" if rows else "nada")

    def on_order(self, dd, _p):
        self.cfg.order = list(ORDERS)[dd.get_selected()]
        self.cfg.save()
        self.rebuild()


def cli(folder, mode):
    """Solo lista (no toca nada); marca con «papelera» lo que la ventana tildaría."""
    t0 = time.monotonic()
    root = os.path.abspath(folder)
    groups, total = buscar.scan(root)
    for g in groups:
        if g.state == "pendiente":
            buscar.compare(g)
        buscar.auto_mark(g, root, mode)
    for g in sorted(groups, key=lambda g: g.key):
        print(f"{visible(g.name)}  —  {buscar.describe(g)}")
        for f in g.files:
            tag = " [" + _("versión {letra}", letra=f.version) + "]" if g.state == "mezcla" else ""
            mark = _(" → papelera") if f.trash else ""
            print(f"    {visible(os.path.relpath(f.path, folder))}  {GLib.format_size(f.size)}  {fecha(f.mtime)}{tag}{mark}"
                  + (f"  ⚠ {f.error}" if f.error else ""))
    print(_("{nombres} entre {total} archivos · copias idénticas de más: {peso} · {segundos:.1f} s",
            nombres=plural(len(groups), _("nombre repetido"), _("nombres repetidos")), total=total,
            peso=GLib.format_size(buscar.freed(groups)), segundos=time.monotonic() - t0))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="late-nola",
                                 description=_("Muestra los archivos que se llaman igual dentro de una carpeta."))
    ap.add_argument("carpeta", nargs="?", help=_("carpeta a revisar"))
    ap.add_argument("--listar", metavar="CARPETA", help=_("solo listar en la terminal (no toca nada)"))
    ap.add_argument("--criterio", choices=list(buscar.MODES), default="subcarpetas",
                    help=_("qué copias marcar con --listar: «subcarpetas» (solo las sueltas de arriba) "
                           "o «una» (todas menos una)"))
    args = ap.parse_args()
    if args.listar:
        return cli(args.listar, args.criterio)
    return ventana.ejecutar("latenola", [os.path.abspath(args.carpeta)] if args.carpeta else [])


if __name__ == "__main__":
    sys.exit(main())
