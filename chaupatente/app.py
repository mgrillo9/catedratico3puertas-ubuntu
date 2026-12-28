"""Chau Patente (suite Catedrático 3 Puertas): su página en la ventana de la suite y el modo
línea de comandos."""

import argparse
import os
import sys
import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_foreign("cairo")
import cairo
from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from catedratico import sistema, ventana
from catedratico.idioma import N_, _, duracion, plural, visible

from . import core, inpaint
from . import edits as ed
from . import trabajo as tj

PREVIEW_MAX = 1600
THUMB = (64, 48)
HINTS = {
    "plates": N_("Arrastrá para tapar un área · click derecho sobre un área para quitarla."),
    "crop": N_("Arrastrá para recortar · arrastrá dentro del recorte para moverlo · click derecho lo quita."),
    "light": N_("Mové los controles o elegí un filtro. «Usar en todas» copia luz y proporción."),
    "export": N_("El tamaño y el formato se aplican a todo lo que guardes."),
}


def to_surface(img):
    """PIL -> cairo.ImageSurface (ARGB32 es BGRA en memoria little-endian)."""
    data = bytearray(img.convert("RGB").convert("RGBA").tobytes("raw", "BGRA"))
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, img.width, img.height, img.width * 4)


def scaled(boxes, r):
    return [core.Box(b.x1 * r, b.y1 * r, b.x2 * r, b.y2 * r, b.score) for b in boxes]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def dropdown(options, selected=None):
    """`options`: clave -> texto en español. Las claves son lo que se guarda en los ajustes:
    no cambian con el idioma."""
    keys = list(options)
    dd = Gtk.DropDown.new_from_strings([_(options[k]) for k in keys])
    if selected in keys:
        dd.set_selected(keys.index(selected))
    dd.keys = keys
    return dd


class Vista(ventana.Pagina):
    clave = "chaupatente"

    def __init__(self, win):
        super().__init__(win)
        self.cfg = tj.Settings.load()
        self.photos, self.rows = [], {}
        self.current = None
        self.preview, self.preview_ratio = None, 1.0
        self.display, self.surface, self.cache = None, None, {}
        self.drag = None
        self.syncing = self.refresh_pending = False
        self.pending = self.batch_total = self.batch_done = self.batch_saved = 0
        self.batch_untouched = 0
        self.batch_started = 0.0
        self.overwrite_ok = False      # ya aceptó sobrescribir de a una, en esta sesión
        self.inhibitor = sistema.SleepInhibitor(self.app, win, self.nombre)

        self.construir()
        self.pool = tj.Pool(self.cfg, lambda kind, ph, r: GLib.idle_add(self._job_done, kind, ph, r))
        if inpaint.lama_path() is None and self.cfg.method == "ia":
            self.hint(_("No se encontró el modelo de IA: se usará el relleno suave."))

    # --- lo que pide la suite -----------------------------------------------------
    def abrir(self, rutas):
        self.add_photos(tj.find_images(rutas, recursive=True))

    def soltar(self, rutas):
        self.abrir(rutas)
        return True

    def atajo(self, nombre):
        accion = {"abrir": self.on_open, "guardar": self.on_save_one}.get(nombre)
        if accion:
            accion(None)
        return accion is not None

    def impide_cerrar(self):
        if self.pending:
            return ("preguntar", _("Todavía se están procesando fotos"),
                    _("Quedan {n}. Si cerrás se detiene; lo ya guardado queda guardado.", n=self.pending))
        return None

    def al_cerrar(self):
        self.inhibitor.release()

    def restaurar(self):
        """Tras cambiar el idioma: la lista, la foto elegida y la pestaña como estaban."""
        actual, self.rows = self.current, {}
        for ph in self.photos:
            self.listbox.append(self.make_row(ph))
            self.update_row(ph)
        if actual is not None:
            self.listbox.select_row(self.rows[actual])
        self.update_progress()

    # --- construcción de la interfaz --------------------------------------------
    def construir(self):
        pestana = self.stack.get_visible_child_name() if hasattr(self, "stack") else "plates"
        header = self.header = Gtk.HeaderBar()
        open_btn = Gtk.Button(label=_("Abrir fotos…"), tooltip_text=_("Revisar fotos una por una (Ctrl+O)"))
        open_btn.connect("clicked", self.on_open)
        folder_btn = Gtk.Button(label=_("Procesar carpeta…"),
                                tooltip_text=_("Tapa y guarda todas las fotos de una carpeta y sus subcarpetas, en segundo plano"))
        folder_btn.connect("clicked", self.on_folder)
        self.acciones = Gtk.Box(spacing=8, css_classes=["acciones"])
        self.acciones.append(open_btn)
        self.acciones.append(folder_btn)

        self.profile_dd = dropdown({k: k for k in tj.PROFILES}, self.cfg.profile)
        self.profile_dd.set_tooltip_text(_("Rendimiento del trabajo en segundo plano"))
        self.profile_dd.connect("notify::selected", self.on_profile)
        header.pack_end(self.profile_dd)
        header.pack_end(Gtk.Label(label=_("Rendimiento"), css_classes=["dim-label"]))

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vhomogeneous=False)
        self.stack.add_titled(self._panel_plates(), "plates", _("Patentes"))
        self.stack.add_titled(self._panel_crop(), "crop", _("Recorte"))
        self.stack.add_titled(self._panel_light(), "light", _("Luz"))
        self.stack.add_titled(self._panel_export(), "export", _("Formato"))
        self.stack.set_visible_child_name(pestana)
        self.acciones.append(self._save_menu())
        save_one = Gtk.Button(label=_("Guardar esta"), tooltip_text="Ctrl+S")
        save_one.connect("clicked", self.on_save_one)
        save_all = Gtk.Button(label=_("Guardar todas"), css_classes=["suggested-action"])
        save_all.connect("clicked", self.on_save_all)
        self.acciones.append(save_one)
        self.acciones.append(save_all)
        self.stack.connect("notify::visible-child-name", lambda *_: (self.refresh(), self.update_hint()))
        header.set_title_widget(Gtk.Label(label=self.nombre, css_classes=["title"], ellipsize=Pango.EllipsizeMode.END))

        self.listbox = Gtk.ListBox()
        self.listbox.connect("row-selected", self.on_row)
        side = Gtk.ScrolledWindow(child=self.listbox, hscrollbar_policy=Gtk.PolicyType.NEVER)

        self.area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.area.set_draw_func(self.draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.on_drag_begin)
        drag.connect("drag-update", self.on_drag_update)
        drag.connect("drag-end", self.on_drag_end)
        self.area.add_controller(drag)
        right = Gtk.GestureClick(button=3)
        right.connect("pressed", self.on_right_click)
        self.area.add_controller(right)

        self.status = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.progress = Gtk.ProgressBar(show_text=True, hexpand=True, valign=Gtk.Align.CENTER)
        stop = Gtk.Button(label=_("Detener"), tooltip_text=_("Vacía la cola; lo ya guardado queda guardado"))
        stop.connect("clicked", self.on_stop)
        self.progress_box = Gtk.Box(spacing=8, visible=False)
        self.progress_box.append(self.progress)
        self.progress_box.append(stop)
        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4,
                         margin_start=10, margin_end=10, margin_top=6, margin_bottom=8)
        bottom.append(self.status)
        bottom.append(self.progress_box)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center.append(self.area)
        center.append(bottom)
        # Las pestañas van sobre su panel y no en la barra de título: así la ventana entra en
        # pantallas de 1280 de ancho.
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=350, hexpand=False)
        panel.append(Gtk.StackSwitcher(stack=self.stack, halign=Gtk.Align.FILL, margin_start=10, margin_end=10,
                                       margin_top=10))
        panel.append(Gtk.ScrolledWindow(child=self.stack, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        body = Gtk.Box()
        body.append(center)
        body.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
        body.append(panel)
        self.poner(Gtk.Paned(start_child=side, end_child=body, position=240, shrink_start_child=False,
                             hexpand=True, vexpand=True))
        self.hint(_("Abrí fotos para revisarlas, o elegí «Procesar carpeta…» para dejarla trabajando sola."))

    def _panel_box(self):
        return Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8,
                       margin_start=16, margin_end=16, margin_top=16, margin_bottom=16)

    def _title(self, text):
        return Gtk.Label(label=text, xalign=0, css_classes=["heading"], margin_top=6)

    def _note(self, text):
        return Gtk.Label(label=text, xalign=0, wrap=True, css_classes=["dim-label"], margin_top=4)

    def _switch_row(self, text, active, cb):
        row = Gtk.Box(spacing=8, margin_top=4)
        row.append(Gtk.Label(label=text, xalign=0, hexpand=True, wrap=True))
        sw = Gtk.Switch(active=active, valign=Gtk.Align.CENTER)
        sw.connect("notify::active", cb)
        row.append(sw)
        return row, sw

    def _panel_plates(self):
        box = self._panel_box()
        box.append(self._title(_("Cómo tapar")))
        self.method_dd = dropdown(tj.METHODS, self.cfg.method)
        self.method_dd.connect("notify::selected", self.on_method)
        box.append(self.method_dd)
        box.append(self._note(_("«Relleno IA» reconstruye el paragolpes alrededor: la patente "
                              "desaparece. Tarda unos segundos por patente y se calcula en segundo plano; "
                              "mientras tanto se ve un desenfoque provisorio.")))
        box.append(self._note(_("Arrastrá sobre la foto para tapar un área que no se detectó. "
                              "Click derecho sobre un área para quitarla (por ejemplo, si marcó "
                              "un cartel con letras).\n\nEn esta pestaña la foto se ve sin girar ni recortar.")))
        return box

    def _panel_crop(self):
        box = self._panel_box()
        box.append(self._title(_("Girar")))
        row = Gtk.Box(spacing=6, homogeneous=True)
        for icon, tip, cb in [("object-rotate-left-symbolic", _("Girar a la izquierda"), lambda *_: self.rotate(90)),
                              ("object-rotate-right-symbolic", _("Girar a la derecha"), lambda *_: self.rotate(-90)),
                              ("object-flip-horizontal-symbolic", _("Espejo horizontal"), self.on_flip)]:
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", cb)
            row.append(b)
        box.append(row)
        box.append(self._title(_("Enderezar")))
        self.straighten = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, -10, 10, 0.1)
        self.straighten.set_digits(1)
        self.straighten.set_draw_value(True)
        self.straighten.add_mark(0, Gtk.PositionType.BOTTOM, None)
        self.straighten.connect("value-changed", self.on_straighten)
        box.append(self.straighten)
        auto = Gtk.Button(label=_("Enderezar automáticamente"),
                          tooltip_text=_("Busca postes, columnas y aristas verticales y nivela la foto"))
        auto.connect("clicked", self.on_auto_straighten)
        box.append(auto)
        box.append(self._title(_("Proporción")))
        self.aspect_dd = dropdown({k: k for k in ed.ASPECTS})
        self.aspect_dd.connect("notify::selected", self.on_aspect)
        box.append(self.aspect_dd)
        self.fit_dd = dropdown(ed.FITS)
        self.fit_dd.connect("notify::selected", self.on_fit)
        box.append(self.fit_dd)
        clear = Gtk.Button(label=_("Quitar recorte"), margin_top=6)
        clear.connect("clicked", self.on_clear_crop)
        box.append(clear)
        box.append(self._note(_("Arrastrá sobre la foto para elegir el recorte; arrastrá dentro "
                              "del recorte para moverlo. «Rellenar» agranda el lienzo hasta la "
                              "proporción sin cortar el auto.")))
        return box

    def _panel_light(self):
        box = self._panel_box()
        box.append(self._title(_("Filtros")))
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=3,
                           min_children_per_line=2, column_spacing=6, row_spacing=6, homogeneous=True)
        auto = Gtk.Button(label=_("Auto"), tooltip_text=_("Ajuste automático según el histograma de esta foto"))
        auto.connect("clicked", self.on_auto_light)
        flow.append(auto)
        for name in ed.PRESETS:
            b = Gtk.Button(label=_(name))
            b.connect("clicked", self.on_preset, name)
            flow.append(b)
        box.append(flow)
        box.append(self._title(_("Ajustes")))
        self.sliders = {}
        for key, (label, lo, hi) in ed.LIGHT.items():
            box.append(Gtk.Label(label=_(label), xalign=0))
            s = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
            s.set_digits(0)
            s.set_draw_value(True)
            s.set_value_pos(Gtk.PositionType.RIGHT)
            s.add_mark(0, Gtk.PositionType.BOTTOM, None)
            s.connect("value-changed", self.on_slider, key)
            self.sliders[key] = s
            box.append(s)
        row = Gtk.Box(spacing=6, homogeneous=True, margin_top=8)
        reset = Gtk.Button(label=_("Restablecer"))
        reset.connect("clicked", self.on_preset, "Original")
        apply_all = Gtk.Button(label=_("Usar en todas"), tooltip_text=_("Copia la luz y la proporción a las fotos "
                               "sin guardar y a las próximas que abras o proceses"))
        apply_all.connect("clicked", self.on_apply_all)
        row.append(reset)
        row.append(apply_all)
        box.append(row)
        return box

    def _panel_export(self):
        ex = self.cfg.export
        box = self._panel_box()
        box.append(self._title(_("Tamaño")))
        self.size_dd = dropdown({k: k for k in ed.SIZES}, ex.size)
        self.size_dd.connect("notify::selected", self.on_export_changed)
        box.append(self.size_dd)
        self.custom_spin = Gtk.SpinButton.new_with_range(320, 12000, 10)
        self.custom_spin.set_value(ex.custom)
        self.custom_spin.set_tooltip_text(_("Lado largo en píxeles"))
        self.custom_spin.connect("value-changed", self.on_export_changed)
        box.append(self.custom_spin)
        row, self.upscale_sw = self._switch_row(_("Permitir agrandar fotos más chicas"), ex.upscale, self.on_export_changed)
        box.append(row)

        box.append(self._title(_("Formato")))
        self.fmt_dd = dropdown({k: k for k in ed.FORMATS}, ex.fmt)
        self.fmt_dd.connect("notify::selected", self.on_export_changed)
        box.append(self.fmt_dd)
        self.fmt_note = self._note(_("Al sobrescribir, cada foto conserva su formato."))
        box.append(self.fmt_note)
        box.append(Gtk.Label(label=_("Calidad"), xalign=0))
        self.quality = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 60, 100, 1)
        self.quality.set_value(ex.quality)
        self.quality.set_digits(0)
        self.quality.set_draw_value(True)
        self.quality.set_value_pos(Gtk.PositionType.RIGHT)
        self.quality.connect("value-changed", self.on_export_changed)
        box.append(self.quality)
        row, self.exif_sw = self._switch_row(_("Conservar datos de cámara (nunca la ubicación GPS)"),
                                             ex.keep_exif, self.on_export_changed)
        box.append(row)

        box.append(self._title(_("Al analizar fotos nuevas")))
        row, self.auto_tilt_sw = self._switch_row(_("Enderezar automáticamente"), ex.auto_straighten,
                                                  self.on_export_changed)
        box.append(row)
        box.append(self._note(_("Recomendado solo si sacás fotos con postes o edificios de fondo; "
                              "si no encuentra verticales claras, no toca la foto.")))
        return box

    def _save_menu(self):
        """El botón que dice cómo se guarda. Adentro, la elección entre copiar o sobrescribir y la carpeta."""
        over = self.cfg.export.overwrite
        self.copy_radio = Gtk.CheckButton(label=_("Hacer copias en una carpeta nueva"), active=not over)
        self.over_radio = Gtk.CheckButton(label=_("Sobrescribir las fotos originales"), active=over,
                                          group=self.copy_radio)
        self.dest_label = Gtk.Label(xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=40,
                                    css_classes=["dim-label"])
        pick = Gtk.Button(label=_("Elegir otra carpeta…"))
        pick.connect("clicked", self.on_pick_dest)
        self.beside_btn = Gtk.Button(label=_("Junto a cada foto"), tooltip_text=_("Volver a la carpeta de siempre"))
        self.beside_btn.connect("clicked", self.on_dest_beside)
        row = Gtk.Box(spacing=8)
        row.append(pick)
        row.append(self.beside_btn)
        self.copy_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_start=28, margin_bottom=8)
        self.copy_box.append(self.dest_label)
        self.copy_box.append(row)
        over_note = Gtk.Label(label=_("Los originales van a la papelera, por si te arrepentís. Los HEIC no se "
                                      "pueden sobrescribir: se guardan como copia."),
                              xalign=0, wrap=True, max_width_chars=40, margin_start=28, css_classes=["dim-label"])
        self.over_radio.connect("toggled", self.on_overwrite)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_start=10, margin_end=10,
                      margin_top=10, margin_bottom=10)
        box.append(Gtk.Label(label=_("Al guardar"), xalign=0, css_classes=["heading"]))
        for w in (self.copy_radio, self.copy_box, self.over_radio, over_note):
            box.append(w)
        self.save_menu = Gtk.MenuButton(popover=Gtk.Popover(child=box),
                                        tooltip_text=_("Elegir entre hacer copias o sobrescribir, y en qué carpeta"))
        self._update_dest_label()
        self._update_export_sensitivity()
        return self.save_menu

    def _update_export_sensitivity(self):
        ex = self.cfg.export
        self.copy_box.set_sensitive(not ex.overwrite)
        self.save_menu.set_label(_("Sobrescribir originales") if ex.overwrite else _("Guardar copias"))
        self.fmt_dd.set_sensitive(not ex.overwrite)
        self.fmt_note.set_visible(ex.overwrite)
        self.custom_spin.set_sensitive(ex.size == "Personalizado")
        self.quality.set_sensitive(ex.overwrite or ex.fmt != "PNG")
        self.exif_sw.set_sensitive(ex.overwrite or ex.fmt != "PNG")

    # --- lista de fotos ------------------------------------------------------------
    def add_photos(self, paths, auto_save=False, root=None):
        known = {p.path for p in self.photos}
        new = []
        for p in paths:
            if p in known:
                continue
            ph = tj.Photo(p, self.cfg.defaults.copy(), root=root)
            ph.auto_save = auto_save
            tj.destination(ph, self.cfg.export)   # en el orden de la lista: la primera se queda con el nombre
            self.photos.append(ph)
            new.append(ph)
            self.listbox.append(self.make_row(ph))
            self.enqueue(ph, "detect")
            self.update_row(ph)
        if new and self.current is None:
            self.listbox.select_row(self.rows[new[0]])
        return new

    def make_row(self, ph):
        pic = Gtk.Picture(content_fit=Gtk.ContentFit.COVER, width_request=THUMB[0], height_request=THUMB[1])
        name = Gtk.Label(label=visible(os.path.basename(ph.path)), xalign=0, ellipsize=Pango.EllipsizeMode.END)
        status = Gtk.Label(xalign=0, css_classes=["dim-label", "caption"], ellipsize=Pango.EllipsizeMode.END)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=2)
        text.append(name)
        text.append(status)
        box = Gtk.Box(spacing=8, margin_start=6, margin_end=6, margin_top=4, margin_bottom=4)
        box.append(pic)
        box.append(text)
        row = Gtk.ListBoxRow(child=box, tooltip_text=visible(ph.path))
        row.photo, row.pic, row.status = ph, pic, status
        self.rows[ph] = row
        return row

    def update_row(self, ph):
        row = self.rows[ph]
        if ph.thumb and row.pic.get_paintable() is not ph.thumb:
            row.pic.set_paintable(ph.thumb)
        if ph.error:
            txt = "⚠ " + visible(ph.error)
        elif ph.boxes is None:
            txt = _("en cola…") if ph.queued else _("sin analizar")
        else:
            n = len(ph.boxes)
            txt = plural(n, _("patente"), _("patentes")) if n else _("sin patentes")
            if self.cfg.method in tj.FILL and self.missing_patches(ph):
                txt += _(" · rellenando…")
        if ph.saved and ph.replaced and not ph.error:
            row.status.set_text(_("✓ original reemplazado"))
        else:
            row.status.set_text((_("✓ guardada · ") if ph.saved else "") + txt)

    def on_row(self, _lb, row):
        if not row:
            return
        ph = row.photo
        if ph is self.current and self.preview is not None:   # volvió a elegirse tras cambiar el idioma
            self.sync_panels()
            self.refresh()
            self.update_hint()
            return
        self.current = ph
        try:
            self.preview, full = core.load_preview(ph.path, PREVIEW_MAX)
        except Exception as ex:  # archivo dañado o ilegible
            self.preview, self.display, self.surface = None, None, None
            self.hint(_("No se pudo abrir: {error}", error=ex))
            self.area.queue_draw()
            return
        self.preview_ratio = self.preview.width / full[0]
        self.cache = {}
        self.sync_panels()
        if ph.boxes is None and not ph.urgent:
            ph.urgent = True  # adelantarla en la cola
            self.enqueue(ph, "detect", prio=0, count=not ph.queued)
        self.ensure_patches(ph)
        self.refresh()
        self.update_hint()

    # --- cola de trabajos ------------------------------------------------------------
    def enqueue(self, ph, kind, prio=1, count=True):
        if self.pending == 0:
            self.batch_total = self.batch_done = self.batch_saved = self.batch_untouched = 0
            self.batch_started = time.monotonic()
            self.inhibitor.acquire(_("Chau Patente está procesando fotos"))
        if kind == "detect":
            ph.queued = True
        if kind == "patch":
            ph.patching = True
        self.pending += 1
        self.batch_total += count
        self.pool.submit(prio, kind, ph)
        self.update_progress()

    def missing_patches(self, ph):
        if self.cfg.method not in tj.FILL or not ph.boxes:
            return []
        return [b for b in ph.boxes if tj.patch_key(self.cfg.method, b) not in ph.patches]

    def ensure_patches(self, ph):
        """Encola el cálculo del relleno de las cajas que todavía no lo tienen."""
        if ph.boxes is not None and not ph.patching and self.missing_patches(ph):
            self.enqueue(ph, "patch", prio=0, count=False)

    def _job_done(self, kind, ph, r):
        self.pending -= 1
        if r.get("dup"):
            # El trabajo repetido de una foto adelantada puede ser el último en volver: igual cierra la tanda.
            if self.pending == 0:
                self.update_progress()
                self.batch_finished()
            return False
        if kind != "patch":
            self.batch_done += 1
        if kind == "detect":
            ph.queued = False
        if kind == "patch":
            ph.patching = False
        if "error" in r:
            ph.error = r["error"]
        if "thumb" in r:
            data, w, h = r["thumb"]
            ph.thumb = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8, GLib.Bytes.new(data), w * 3)
        if "saved" in r:
            ph.saved, ph.error = True, None
            if r.get("untouched"):
                self.batch_untouched += 1
            else:
                self.batch_saved += 1
        if r.get("replaced") and ph is self.current:    # el archivo cambió: se vuelve a leer
            self.preview = None
            self.on_row(None, self.rows[ph])
        if kind == "tilt" and ph is self.current:
            if r.get("tilt"):
                ph.edits.straighten = r["tilt"]
                self.sync_panels()
                self.edited()
                self.hint(_("Enderezada {grados:+.1f}°.", grados=r["tilt"]))
            elif "error" not in r:
                self.hint(_("No encontré líneas verticales claras: la dejo como está."))
        self.update_row(ph)
        if ph is self.current:
            if "boxes" in r or "patches" in r or "tilt" in r:
                self.cache = {}
                if "tilt" in r and kind == "detect":
                    self.sync_panels()
                self.refresh()
            if kind != "tilt":
                self.update_hint()
            if r.get("untouched"):
                self.hint(_("Esta foto no tiene cambios: el original queda como está."))
            elif r.get("replaced"):
                self.hint(_("Original reemplazado. El anterior está en la papelera."))
            elif "saved" in r:
                rel = sistema.ruta_relativa(r["saved"], os.path.dirname(ph.path))
                self.hint(_("Guardada en {donde}", donde=r["saved"] if rel.startswith("..") else rel))
            if kind == "patch" or kind == "detect":
                self.ensure_patches(ph)  # por si se agregaron cajas mientras tanto
        self.update_progress()
        if self.pending == 0:
            self.batch_finished()
        return False

    def batch_finished(self):
        self.inhibitor.release()
        if self.batch_saved:
            msg = _("Listo: {fotos} en {tiempo}.",
                    fotos=plural(self.batch_saved, _("foto guardada"), _("fotos guardadas")),
                    tiempo=duracion(time.monotonic() - self.batch_started))
            if self.batch_untouched:
                msg += " " + _("Sin cambios, quedaron como estaban: {n}.", n=self.batch_untouched)
            self.hint(msg)
            note = Gio.Notification.new(_("{programa} terminó", programa=self.nombre))
            note.set_body(msg)
            self.app.send_notification("lote", note)
        elif self.batch_untouched > 1:
            self.hint(_("Sin cambios, quedaron como estaban: {n}.", n=self.batch_untouched))

    def update_progress(self):
        self.progress_box.set_visible(self.pending > 0)
        if self.pending <= 0:
            self.set_trabajo(None)
            return
        total = max(self.batch_total, self.batch_done, 1)
        self.set_trabajo(_("{hechas} de {total}", hechas=self.batch_done, total=total))
        txt = f"{self.trabajo} · {_(self.cfg.profile).lower()}"
        if self.batch_done >= 2:
            per = (time.monotonic() - self.batch_started) / self.batch_done
            txt += _(" · faltan ~{tiempo}", tiempo=duracion(per * (total - self.batch_done)))
        self.progress.set_fraction(self.batch_done / total)
        self.progress.set_text(txt)

    def on_stop(self, _b):
        dropped = self.pool.drain()
        for _p, _s, _kind, ph in dropped:
            ph.queued = ph.urgent = ph.auto_save = ph.patching = False
            self.update_row(ph)
        self.pending -= len(dropped)
        self.batch_total = self.batch_done + self.pending
        self.update_progress()
        if self.pending == 0:
            self.batch_finished()
        self.hint(_("Detenido: se cancelaron {n} trabajos. Seleccioná una foto para analizarla.", n=len(dropped)))

    def on_profile(self, dd, _p):
        name = dd.keys[dd.get_selected()]
        self.pool.set_profile(name)
        self.cfg.save()
        p = tj.PROFILES[name]
        self.hint(_("Rendimiento «{perfil}»: {fotos}, {hilos} cada una. La foto en curso termina con el "
                    "perfil anterior.", perfil=_(name),
                    fotos=plural(p["workers"], _("foto a la vez"), _("fotos a la vez")),
                    hilos=plural(p["threads"], _("hilo"), _("hilos"))))
        self.update_progress()

    # --- vista previa -------------------------------------------------------------------
    def mode(self):
        return self.stack.get_visible_child_name()

    def schedule_refresh(self):
        if not self.refresh_pending:
            self.refresh_pending = True
            GLib.timeout_add(30, self._refresh_cb)

    def _refresh_cb(self):
        self.refresh_pending = False
        self.refresh()
        return False

    def covered_preview(self, ph):
        """Vista previa con las patentes tapadas. Para los rellenos se usan los parches
        ya calculados (achicados); las cajas sin parche todavía van desenfocadas."""
        boxes = ph.boxes or []
        method = self.cfg.method
        if method not in tj.FILL:
            return core.apply(self.preview, scaled(boxes, self.preview_ratio), method) if boxes else self.preview
        ready = [ph.patches[k] for b in boxes if (k := tj.patch_key(method, b)) in ph.patches]
        waiting = [b for b in boxes if tj.patch_key(method, b) not in ph.patches]
        out = inpaint.paste(self.preview, ready, self.preview_ratio) if ready else self.preview
        return core.apply(out, scaled(waiting, self.preview_ratio), "blur") if waiting else out

    def refresh(self):
        ph = self.current
        if not ph or self.preview is None:
            self.area.queue_draw()
            return
        e = ph.edits
        # Cache en dos niveles: tapado (cajas, método, parches listos) y orientación (giros).
        key = (id(ph), self.cfg.method, tuple((b.x1, b.y1, b.x2, b.y2) for b in ph.boxes or []), len(ph.patches))
        if self.cache.get("base_key") != key:
            self.cache = {"base_key": key, "base": self.covered_preview(ph)}
        gkey = key + (e.rot, e.flip, e.straighten)
        if self.cache.get("geom_key") != gkey:
            self.cache["geom_key"] = gkey
            self.cache["geom"] = ed.orient(self.cache["base"], e)
        mode = self.mode()
        if mode == "plates":
            img = self.cache["base"]
        elif mode == "crop":
            img = self.cache["geom"]
        else:
            img = ed.frame(self.cache["geom"], e)
        self.display = ed.light(img, e)
        self.surface = to_surface(self.display)
        self.area.queue_draw()

    def fit(self):
        W, H = self.area.get_width(), self.area.get_height()
        dw, dh = self.display.size
        s = min(W / dw, H / dh) * 0.97
        return s, (W - dw * s) / 2, (H - dh * s) / 2

    def draw(self, _area, cr, _w, _h):
        if self.surface is None or self.display is None:
            return
        s, ox, oy = self.fit()
        dw, dh = self.display.size
        cr.save()
        cr.translate(ox, oy)
        cr.scale(s, s)
        cr.set_source_surface(self.surface, 0, 0)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()
        mode = self.mode()
        if mode == "plates":
            k = s * self.preview_ratio
            cr.set_line_width(2)
            for b in self.current.boxes or []:
                waiting = self.cfg.method in tj.FILL and tj.patch_key(self.cfg.method, b) not in self.current.patches
                if waiting:
                    cr.set_source_rgba(1, 0.75, 0.1, 0.95)
                    cr.set_dash([6, 4])
                else:
                    cr.set_source_rgba(1, 0.25, 0.2, 0.9)
                    cr.set_dash([])
                cr.rectangle(ox + b.x1 * k, oy + b.y1 * k, (b.x2 - b.x1) * k, (b.y2 - b.y1) * k)
                cr.stroke()
            cr.set_dash([])
            if self.drag and self.drag["kind"] == "box":
                x0, y0, x1, y1 = self.drag["rect"]
                cr.set_source_rgba(0.2, 0.6, 1, 0.9)
                cr.rectangle(min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
                cr.stroke()
        elif mode == "crop":
            box = ed.crop_box(self.current.edits, (dw, dh))
            if not box:
                return
            x1, y1 = ox + box[0] * dw * s, oy + box[1] * dh * s
            x2, y2 = ox + box[2] * dw * s, oy + box[3] * dh * s
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            cr.rectangle(ox, oy, dw * s, dh * s)
            cr.rectangle(x1, y1, x2 - x1, y2 - y1)
            cr.set_source_rgba(0, 0, 0, 0.55)
            cr.fill()
            cr.set_source_rgba(1, 1, 1, 0.45)
            cr.set_line_width(1)
            for t in (1 / 3, 2 / 3):  # regla de tercios
                cr.move_to(x1 + (x2 - x1) * t, y1)
                cr.line_to(x1 + (x2 - x1) * t, y2)
                cr.move_to(x1, y1 + (y2 - y1) * t)
                cr.line_to(x2, y1 + (y2 - y1) * t)
            cr.stroke()
            cr.set_source_rgb(1, 1, 1)
            cr.set_line_width(2)
            cr.rectangle(x1, y1, x2 - x1, y2 - y1)
            cr.stroke()

    def hint(self, text):
        self.status.set_text(text)

    def update_hint(self):
        ph = self.current
        if not ph:
            return
        if ph.error:
            self.hint("⚠ " + visible(ph.error))
        elif ph.boxes is None:
            self.hint(_("Buscando patentes…"))
        elif self.missing_patches(ph):
            self.hint(_("Rellenando con IA… (el recuadro punteado se reemplaza solo)"))
        else:
            n = len(ph.boxes)
            self.hint(f"{plural(n, _('patente'), _('patentes'))} · {_(HINTS[self.mode()])}")

    # --- mouse --------------------------------------------------------------------------
    def to_norm(self, x, y):
        """Pantalla -> fracciones 0..1 de la imagen mostrada."""
        s, ox, oy = self.fit()
        dw, dh = self.display.size
        return (x - ox) / (s * dw), (y - oy) / (s * dh)

    def on_drag_begin(self, _g, x, y):
        ph = self.current
        if not ph or self.display is None:
            return
        mode = self.mode()
        if mode == "plates" and ph.boxes is not None:
            self.drag = {"kind": "box", "rect": [x, y, x, y]}
        elif mode == "crop":
            u, v = self.to_norm(x, y)
            box = ed.crop_box(ph.edits, self.display.size)
            if box and box[0] <= u <= box[2] and box[1] <= v <= box[3]:
                self.drag = {"kind": "move", "start": (u, v), "orig": box}
            else:
                self.drag = {"kind": "crop", "anchor": (clamp(u), clamp(v)), "orig": ph.edits.crop}

    def on_drag_update(self, g, dx, dy):
        if not self.drag:
            return
        _ok, sx, sy = g.get_start_point()
        x, y = sx + dx, sy + dy
        e = self.current.edits
        kind = self.drag["kind"]
        if kind == "box":
            self.drag["rect"][2:] = [x, y]
        elif kind == "move":
            u, v = self.to_norm(x, y)
            x1, y1, x2, y2 = self.drag["orig"]
            w, h = x2 - x1, y2 - y1
            nx = clamp(x1 + u - self.drag["start"][0], 0, 1 - w)
            ny = clamp(y1 + v - self.drag["start"][1], 0, 1 - h)
            e.crop = (nx, ny, nx + w, ny + h)
        else:
            e.crop = self._crop_from_drag(*self.drag["anchor"], *self.to_norm(x, y))
        self.area.queue_draw()

    def _crop_from_drag(self, au, av, u, v):
        """Rectángulo desde el ancla hasta el puntero, respetando la proporción elegida."""
        dw, dh = self.display.size
        ax, ay = au * dw, av * dh
        cx, cy = clamp(u) * dw, clamp(v) * dh
        w, h = abs(cx - ax), abs(cy - ay)
        sx, sy = (1 if cx >= ax else -1), (1 if cy >= ay else -1)
        e = self.current.edits
        ratio = ed.aspect_value(e.aspect, (dw, dh)) if e.fit == "recortar" else None
        if ratio and w and h:
            if w / h > ratio:
                w = h * ratio
            else:
                h = w / ratio
        x2, y2 = ax + sx * w, ay + sy * h
        return (min(ax, x2) / dw, min(ay, y2) / dh, max(ax, x2) / dw, max(ay, y2) / dh)

    def on_drag_end(self, _g, _dx, _dy):
        drag, self.drag = self.drag, None
        if not drag:
            return
        ph = self.current
        if drag["kind"] == "box":
            x0, y0, x1, y1 = drag["rect"]
            if abs(x1 - x0) > 6 and abs(y1 - y0) > 4:
                s, ox, oy = self.fit()
                k = s * self.preview_ratio
                ph.boxes.append(core.Box((min(x0, x1) - ox) / k, (min(y0, y1) - oy) / k,
                                         (max(x0, x1) - ox) / k, (max(y0, y1) - oy) / k))
                self.edited()
                self.ensure_patches(ph)
                self.update_hint()
            else:
                self.area.queue_draw()
            return
        c = ph.edits.crop
        if drag["kind"] == "crop" and (not c or c[2] - c[0] < 0.03 or c[3] - c[1] < 0.03):
            ph.edits.crop = drag["orig"]  # fue un click, no un recorte
        self.edited(redraw_only=self.mode() == "crop")

    def on_right_click(self, _g, _n, x, y):
        ph = self.current
        if not ph or self.display is None:
            return
        if self.mode() == "crop":
            self.on_clear_crop(None)
            return
        if self.mode() != "plates" or not ph.boxes:
            return
        s, ox, oy = self.fit()
        k = s * self.preview_ratio
        ix, iy = (x - ox) / k, (y - oy) / k
        for b in reversed(ph.boxes):
            if b.x1 <= ix <= b.x2 and b.y1 <= iy <= b.y2:
                ph.boxes.remove(b)
                self.edited()
                self.update_hint()
                return

    # --- edición --------------------------------------------------------------------------
    def edited(self, redraw_only=False):
        ph = self.current
        ph.saved = False
        self.update_row(ph)
        if redraw_only:
            self.area.queue_draw()
        else:
            self.schedule_refresh()

    def sync_panels(self):
        e = self.current.edits
        self.syncing = True
        self.straighten.set_value(e.straighten)
        self.aspect_dd.set_selected(self.aspect_dd.keys.index(e.aspect))
        self.fit_dd.set_selected(self.fit_dd.keys.index(e.fit))
        for k, s in self.sliders.items():
            s.set_value(getattr(e, k))
        self.syncing = False

    def on_method(self, dd, _p):
        self.cfg.method = dd.keys[dd.get_selected()]
        self.cfg.save()
        self._unsave()
        if self.current:
            self.ensure_patches(self.current)
            self.refresh()
            self.update_hint()

    def on_slider(self, scale, key):
        if self.syncing or not self.current:
            return
        setattr(self.current.edits, key, int(scale.get_value()))
        self.edited()

    def on_preset(self, _b, name):
        if not self.current:
            return
        self.current.edits = ed.with_light(self.current.edits, ed.PRESETS[name])
        self.sync_panels()
        self.edited()

    def on_auto_light(self, _b):
        if not self.current or self.preview is None:
            return
        self.current.edits = ed.with_light(self.current.edits, ed.auto_light(self.preview))
        self.sync_panels()
        self.edited()

    def rotate(self, delta):
        if not self.current:
            return
        e = self.current.edits
        e.rot = (e.rot + delta) % 360
        e.crop = None  # el recorte manual ya no aplica; el de la proporción se recalcula
        self.edited()

    def on_flip(self, _b):
        if not self.current:
            return
        e = self.current.edits
        e.flip = not e.flip
        if e.crop:
            x1, y1, x2, y2 = e.crop
            e.crop = (1 - x2, y1, 1 - x1, y2)
        self.edited()

    def on_straighten(self, scale):
        if self.syncing or not self.current:
            return
        self.current.edits.straighten = round(scale.get_value(), 1)
        self.edited()

    def on_auto_straighten(self, _b):
        if self.current:
            self.hint(_("Buscando líneas verticales…"))
            self.enqueue(self.current, "tilt", prio=0, count=False)

    def on_aspect(self, dd, _p):
        if self.syncing or not self.current:
            return
        self.current.edits.aspect = dd.keys[dd.get_selected()]
        self.current.edits.crop = None
        self.edited()

    def on_fit(self, dd, _p):
        if self.syncing or not self.current:
            return
        self.current.edits.fit = dd.keys[dd.get_selected()]
        self.current.edits.crop = None
        self.edited()

    def on_clear_crop(self, _b):
        if not self.current:
            return
        self.current.edits.crop = None
        self.current.edits.aspect = "Libre"
        self.sync_panels()
        self.edited()

    def on_apply_all(self, _b):
        if not self.current:
            return
        src = self.current.edits
        d = self.cfg.defaults = ed.with_light(ed.Edits(aspect=src.aspect, fit=src.fit), src.light())
        self.cfg.save()
        n = 0
        for ph in self.photos:
            if ph is self.current or ph.saved:
                continue
            straighten = ph.edits.straighten
            ph.edits = d.copy()
            ph.edits.straighten = straighten
            n += 1
        self.hint(_("Luz y proporción «{proporcion}» aplicadas a las fotos sin guardar ({n}) y a las próximas.",
                    proporcion=_(src.aspect), n=n))

    # --- exportación ----------------------------------------------------------------------
    def on_export_changed(self, *_a):
        ex = self.cfg.export
        ex.size = self.size_dd.keys[self.size_dd.get_selected()]
        ex.custom = int(self.custom_spin.get_value())
        ex.upscale = self.upscale_sw.get_active()
        ex.fmt = self.fmt_dd.keys[self.fmt_dd.get_selected()]
        ex.quality = int(self.quality.get_value())
        ex.keep_exif = self.exif_sw.get_active()
        ex.auto_straighten = self.auto_tilt_sw.get_active()
        self._update_export_sensitivity()
        self.cfg.save()
        for ph in self.photos:
            ph.saved = False
            self.update_row(ph)

    def _unsave(self):
        """Cambió cómo o dónde se guarda: hay que volver a guardar, menos lo que ya reemplazó al original."""
        for ph in self.photos:
            ph.saved = ph.saved and ph.replaced
            self.update_row(ph)

    def on_overwrite(self, radio):
        self.cfg.export.overwrite = radio.get_active()
        self.cfg.save()
        self._update_export_sensitivity()
        self._unsave()

    def confirm_overwrite(self, n, seguir):
        """Pregunta antes de reemplazar `n` originales y, si acepta, llama a `seguir`."""
        detalle = _("Las fotos con cambios reemplazan a las originales, que van a la papelera.")
        if not self.cfg.export.keep_exif:
            detalle += "\n\n" + _("Se guardan sin los datos de cámara (fecha, modelo). Para conservarlos, activalo en "
                                  "la pestaña «Formato».")
        dlg = Gtk.AlertDialog(message=_("¿Sobrescribir {fotos}?", fotos=plural(n, _("foto original"), _("fotos originales"))),
                              detail=detalle, buttons=[_("Cancelar"), _("Sobrescribir")],
                              cancel_button=0, default_button=0)

        def respuesta(d, res):
            try:
                if d.choose_finish(res) == 1:
                    seguir()
            except GLib.Error:
                pass
        dlg.choose(self.win, None, respuesta)

    def _update_dest_label(self):
        d = self.cfg.export.out_dir
        self.beside_btn.set_visible(bool(d))
        self.dest_label.set_text(_("Todo en «{carpeta}» (se replican las subcarpetas)", carpeta=visible(d)) if d
                                 else _("Subcarpeta «{carpeta}» junto a cada foto", carpeta=tj.OUT_DIRNAME))

    def on_pick_dest(self, _b):
        Gtk.FileDialog(title=_("Carpeta de salida")).select_folder(self.win, None, self._dest_chosen)

    def _dest_chosen(self, dlg, res):
        try:
            self.cfg.export.out_dir = dlg.select_folder_finish(res).get_path()
        except GLib.Error:
            return
        self.cfg.save()
        self._update_dest_label()

    def on_dest_beside(self, _b):
        self.cfg.export.out_dir = None
        self.cfg.save()
        self._update_dest_label()

    # --- abrir / guardar / cerrar ------------------------------------------------------------
    def on_open(self, _b):
        dlg = Gtk.FileDialog(title=_("Elegí fotos para revisar"))
        f = Gtk.FileFilter(name=_("Imágenes"))
        for e in tj.EXTS:
            f.add_suffix(e[1:])
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(f)
        dlg.set_filters(filters)
        dlg.open_multiple(self.win, None, self._opened)

    def _opened(self, dlg, res):
        try:
            files = dlg.open_multiple_finish(res)
        except GLib.Error:
            return
        self.add_photos([files.get_item(i).get_path() for i in range(files.get_n_items())])

    def on_folder(self, _b):
        Gtk.FileDialog(title=_("Elegí la carpeta a procesar")).select_folder(self.win, None, self._folder_chosen)

    def _folder_chosen(self, dlg, res):
        try:
            folder = dlg.select_folder_finish(res).get_path()
        except GLib.Error:
            return
        self.process_folder(folder)

    def process_folder(self, folder, confirmado=False):
        paths = tj.find_images([folder], recursive=True)
        if not paths:
            self.hint(_("No hay fotos en «{carpeta}».", carpeta=os.path.basename(folder)))
            return
        ex = self.cfg.export
        if ex.overwrite and not confirmado:
            self.confirm_overwrite(len(paths), lambda: self.process_folder(folder, confirmado=True))
            return
        # Retomar donde quedó: lo que ya tiene su versión tapada se saltea.
        todo = [p for p in paths if tj.overwrites(ph := tj.Photo(p, None, folder), ex)
                or not os.path.exists(tj.destination(ph, ex, reserve=False))]
        new = self.add_photos(todo, auto_save=True, root=folder)
        msg = _("Procesando {fotos} de «{carpeta}» en modo {modo}",
                fotos=plural(len(new), _("foto"), _("fotos")), carpeta=os.path.basename(folder),
                modo=_(self.cfg.profile).lower())
        if len(paths) > len(todo):
            msg += _(" (se saltearon {n} ya tapadas)", n=len(paths) - len(todo))
        self.hint(msg + _(". Podés minimizar la ventana o pasar a otro programa: te aviso al terminar."))

    def on_save_one(self, _b):
        ph = self.current
        if not ph:
            return
        if ph.boxes is None:
            self.hint(_("Esperá a que termine de buscar patentes en esta foto."))
            return
        if tj.overwrites(ph, self.cfg.export) and not self.overwrite_ok:
            def seguir():
                self.overwrite_ok = True
                self._save_one(ph)
            self.confirm_overwrite(1, seguir)
            return
        self._save_one(ph)

    def _save_one(self, ph):
        self.enqueue(ph, "save", prio=0)
        self.hint(_("Guardando…"))

    def on_save_all(self, _b):
        n = sum(1 for ph in self.photos if not ph.saved and tj.overwrites(ph, self.cfg.export))
        if n:
            self.confirm_overwrite(n, self._save_all)
        else:
            self._save_all()

    def _save_all(self):
        n = 0
        for ph in self.photos:
            if ph.saved:
                continue
            n += 1
            if ph.boxes is not None:
                self.enqueue(ph, "save")
            else:
                ph.auto_save = True  # se guarda apenas se analice
                if not ph.queued:
                    self.enqueue(ph, "detect")
        self.hint(_("Guardando {fotos}…", fotos=plural(n, _("foto"), _("fotos"))) if n
                  else _("No hay fotos nuevas para guardar."))


def cli(args):
    cfg = tj.Settings.load()
    cfg.method, cfg.profile = args.metodo, args.rendimiento
    ex = cfg.export
    ex.size, ex.fmt = args.tamano, args.formato
    if args.calidad:
        ex.quality = args.calidad
    if args.salida:
        ex.out_dir = os.path.abspath(args.salida)
    ex.auto_straighten = args.enderezar
    ex.overwrite = args.sobrescribir     # nunca se hereda de lo elegido en la ventana
    defaults = ed.with_light(ed.Edits(aspect=args.proporcion, fit=args.ajuste), ed.PRESETS[args.luz])
    jobs = []
    for inp in args.inputs:
        root = os.path.abspath(inp) if os.path.isdir(inp) else None
        for p in tj.find_images([inp], recursive=args.recursivo):
            ph = tj.Photo(p, defaults.copy(), root=root)
            ph.auto_save = True
            tj.destination(ph, ex)   # en el orden de la lista: la primera se queda con el nombre
            jobs.append(ph)
    if not jobs:
        print(_("No hay fotos para procesar."))
        return 1
    done = threading.Event()
    count = [0]
    t0 = time.monotonic()

    def post(_kind, ph, r):
        count[0] += 1
        n = len(ph.boxes or [])
        print(f"[{count[0]}/{len(jobs)}] {visible(ph.path)}: " + (f"⚠ {visible(r["error"])}" if "error" in r
              else f"{plural(n, _('patente'), _('patentes'))} -> {visible(r.get("saved") or "")}"), flush=True)
        if count[0] == len(jobs):
            done.set()

    pool = tj.Pool(cfg, post)
    p = tj.PROFILES[cfg.profile]
    print(_("Rendimiento «{perfil}»: {fotos} foto(s) a la vez × {hilos} hilo(s)", perfil=_(cfg.profile),
            fotos=p["workers"], hilos=p["threads"]), flush=True)
    for ph in jobs:
        pool.submit(1, "detect", ph)
    done.wait()
    print(_("Listo en {tiempo}.", tiempo=duracion(time.monotonic() - t0)))
    return 0


def main():
    ap = argparse.ArgumentParser(prog="chau-patente", description=_("Tapa las patentes de autos en fotos."))
    ap.add_argument("inputs", nargs="*", help=_("fotos o carpetas"))
    ap.add_argument("--auto", action="store_true", help=_("procesar sin abrir la ventana"))
    ap.add_argument("--recursivo", action="store_true", help=_("incluir subcarpetas (modo --auto)"))
    ap.add_argument("--metodo", choices=list(tj.METHODS), default="ia")
    ap.add_argument("--rendimiento", choices=list(tj.PROFILES), default="Normal")
    ap.add_argument("--luz", choices=list(ed.PRESETS), default="Original", help=_("filtro de luz"))
    ap.add_argument("--proporcion", choices=list(ed.ASPECTS), default="Libre")
    ap.add_argument("--ajuste", choices=list(ed.FITS), default="recortar", help=_("recortar o rellenar a la proporción"))
    ap.add_argument("--enderezar", action="store_true", help=_("enderezar automáticamente"))
    ap.add_argument("--tamano", choices=list(ed.SIZES), default="Original")
    ap.add_argument("--formato", choices=list(ed.FORMATS), default="JPEG")
    ap.add_argument("--calidad", type=int, help="60-100")
    ap.add_argument("--salida", help=_("carpeta de salida (por defecto: <carpeta>/{nombre})", nombre=tj.OUT_DIRNAME))
    ap.add_argument("--sobrescribir", action="store_true",
                    help=_("reemplazar las fotos originales, que van a la papelera"))
    args = ap.parse_args()
    if args.auto:
        if not args.inputs:
            ap.error(_("--auto necesita al menos una foto o carpeta"))
        return cli(args)
    return ventana.ejecutar("chaupatente", [os.path.abspath(p) for p in args.inputs])


if __name__ == "__main__":
    sys.exit(main())
