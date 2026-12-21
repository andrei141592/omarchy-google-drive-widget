"""Desktop settings. Rclone manages authentication in the user's terminal."""
import locale
import subprocess as sp
import gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Gio, GLib
import core as c

RO = (locale.getlocale()[0] or "").startswith("ro")


def t(en, ro):
    return ro if RO else en


def box(vertical=True, gap=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL, spacing=gap)


def label(text):
    return Gtk.Label(label=text, xalign=0, wrap=True, hexpand=True)


def button(text, fn):
    b = Gtk.Button(label=text)
    b.connect("clicked", lambda *_: fn())
    return b


def row(parent, text, *widgets):
    line = box(False, 8)
    if text:
        line.append(label(text))
    for widget in widgets:
        line.append(widget)
    parent.append(line)
    return line


def spin(n, maximum):
    widget = Gtk.SpinButton.new_with_range(0, maximum, 1)
    widget.set_value(n)
    return widget


class Settings(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=t("Google Drive settings", "Setări Google Drive"))
        self.set_default_size(620, 550)
        shell = box()
        for edge in ("top", "bottom", "start", "end"):
            getattr(shell, "set_margin_" + edge)(18)
        self.set_child(shell)
        self.tabs = Gtk.Notebook(vexpand=True)
        shell.append(self.tabs)
        self.message = label("")
        shell.append(self.message)
        self.folder_page()
        self.preferences()
        self.history()

    def page(self, title):
        content = box()
        for edge in ("top", "bottom", "start", "end"):
            getattr(content, "set_margin_" + edge)(16)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(content)
        self.tabs.append_page(scroll, Gtk.Label(label=title))
        return content

    def attempt(self, fn):
        try:
            fn()
            self.message.set_text(t("Saved", "Salvat"))
        except Exception as exc:
            self.message.set_text(str(exc)[:240])

    def confirm(self, title, body, fn):
        d = Gtk.AlertDialog(message=title, detail=body)
        d.set_buttons([t("Cancel", "Anulează"), t("Confirm", "Confirmă")])
        d.set_cancel_button(0)
        d.set_default_button(0)

        def finish(dialog, result):
            if dialog.choose_finish(result) == 1:
                self.attempt(fn)
        d.choose(self, None, finish)

    def folder_page(self):
        page = self.page(t("Folders", "Dosare"))
        self.entries = box()
        page.append(self.entries)
        self.refresh()
        page.append(Gtk.Separator())
        self.path = Gtk.Entry(hexpand=True, placeholder_text=t("Local folder", "Dosar local"))
        row(page, "", self.path, button(t("Browse…", "Alege…"), self.choose))
        self.remote = Gtk.DropDown()
        self.load_remotes()
        row(page, t("Drive connection", "Conexiune Drive"), self.remote,
            button("↻", lambda: self.attempt(self.load_remotes)))
        self.dest = Gtk.Entry(placeholder_text=t("Empty Drive folder, e.g. Laptop/Notes",
                                                 "Dosar Drive gol, de exemplu Laptop/Note"))
        page.append(self.dest)
        row(page, "", button(t("Add folder", "Adaugă dosar"), self.add),
            button(t("Manage connections…", "Conexiuni…"), self.manage))
        page.append(label(t("Connections open in rclone config. Refresh the list after changes.",
                            "Conexiunile se deschid în rclone config. Actualizează lista după modificări.")))

    def manage(self):
        try:
            sp.Popen(["xdg-terminal-exec", "rclone", "config"])
        except OSError as exc:
            self.message.set_text(str(exc))

    def load_remotes(self):
        try:
            self.remote.set_model(Gtk.StringList.new(c.remotes()))
        except (OSError, sp.SubprocessError) as exc:
            self.message.set_text(str(exc)[:240])

    def choose(self):
        dialog = Gtk.FileDialog()
        def finish(d, result):
            try:
                self.path.set_text(d.select_folder_finish(result).get_path() or "")
            except GLib.Error:
                pass
        dialog.select_folder(self, None, finish)

    def add(self):
        item = self.remote.get_selected_item()
        if not item or not self.path.get_text() or not self.dest.get_text():
            self.message.set_text(t("Choose both folders and a connection.", "Alege dosarele și conexiunea."))
            return
        path, remote, dest = self.path.get_text(), item.get_string(), self.dest.get_text()
        def apply():
            c.add(path, remote, dest)
            self.refresh()
            self.path.set_text("")
            self.dest.set_text("")
        self.confirm(t("Enable two-way sync?", "Activezi sincronizarea bidirecțională?"),
                     f"{path}\n↔ {remote}:{dest}\n\n" +
                     t("The first run uploads local files to an empty destination. Later deletions propagate in both directions.",
                       "Prima rulare încarcă fișierele în destinația goală. Ștergerile ulterioare se propagă în ambele direcții."), apply)

    def disconnect(self, p):
        def apply():
            c.remove(p["id"])
            self.refresh()
        self.confirm(t("Disconnect folder?", "Deconectezi dosarul?"), p["folder"] + "\n" +
                     t("Both copies and sync history will be retained.", "Ambele copii și istoricul vor fi păstrate."), apply)

    def refresh(self):
        while self.entries.get_first_child():
            self.entries.remove(self.entries.get_first_child())
        cfg = c.config()
        for p in cfg["pairs"]:
            row(self.entries, p["folder"] + "\n↔ " + c.target(p),
                button(t("Disconnect", "Deconectează"), lambda p=p: self.disconnect(p)))
        for p in cfg.get("detached", []):
            row(self.entries, p["folder"] + "\n↔ " + c.target(p),
                button(t("Reconnect", "Reconectează"), lambda p=p: self.reconnect(p)))

    def reconnect(self, p):
        def apply():
            c.reconnect(p["id"])
            self.refresh()
        self.confirm(t("Resume this folder?", "Reiei sincronizarea?"),
                     c.target(p) + "\n" + t("Changes and deletions since disconnection may propagate.",
                                            "Modificările și ștergerile de la deconectare se pot propaga."), apply)

    def preferences(self):
        cfg = c.config()
        page = self.page(t("Sync settings", "Sincronizare"))
        self.interval = Gtk.DropDown.new_from_strings([str(v) + " min" for v in c.INTERVALS])
        self.interval.set_selected(c.INTERVALS.index(cfg["minutes"]))
        self.limit = spin(cfg["bandwidth"], 1048576)
        self.warning = spin(cfg["warn"], 100)
        self.notifications = Gtk.Switch(active=cfg["notifications"], valign=Gtk.Align.CENTER)
        row(page, t("Sync every", "Sincronizează la"), self.interval)
        row(page, t("Bandwidth in KiB/s (0 = unlimited)", "Limită KiB/s (0 = nelimitat)"), self.limit)
        row(page, t("Failure and storage notifications", "Notificări de eroare și spațiu"), self.notifications)
        row(page, t("Warn at % used (0 = off)", "Alertă la % utilizat (0 = oprit)"), self.warning)
        page.append(label(t("Additional exclusions for all folders, one per line. Examples include *.tmp, cache/ and notes.txt.",
                            "Excluderi suplimentare pentru toate dosarele, una pe linie. Exemple: *.tmp, cache/ și notes.txt.")))
        self.filters = Gtk.TextView(monospace=True, height_request=75)
        self.filters.get_buffer().set_text("\n".join(cfg["exclude"]))
        page.append(self.filters)
        page.append(button(t("Save settings", "Salvează setările"), self.apply))

    def apply(self):
        buf = self.filters.get_buffer()
        rules = [s.strip() for s in buf.get_text(*buf.get_bounds(), False).splitlines() if s.strip()]
        options = dict(minutes=c.INTERVALS[self.interval.get_selected()],
                       bandwidth=self.limit.get_value_as_int(), warn=self.warning.get_value_as_int(),
                       notifications=self.notifications.get_active(), exclude=rules)
        def apply():
            with c.locked():
                c.save(dict(c.config(), **options))
        if rules != c.config()["exclude"]:
            self.confirm(t("Apply filters to all pairs?", "Aplici filtrele tuturor dosarelor?"),
                         t("Removing exclusions can upload previously private files or create conflicts. Large changes can trip deletion protection.",
                           "Eliminarea excluderilor poate încărca fișiere private sau crea conflicte. Modificările mari pot activa protecția la ștergere."), apply)
        else:
            self.attempt(apply)

    def history(self):
        page = self.page(t("Activity", "Activitate"))
        items = box()
        def fill():
            while items.get_first_child():
                items.remove(items.get_first_child())
            events = c.read(c.STATE / "events.json", [])
            if not events:
                items.append(label(t("No recent changes", "Nicio modificare recentă")))
            for ev in events:
                stamp = c.dt.datetime.fromtimestamp(ev["at"]).strftime("%d %b %H:%M")
                kind = {"up":"↑", "down":"↓", "conflict":"⚠", "delete":"×", "change":"↻"}.get(ev["kind"], "↻")
                if ev.get("updated"):
                    kind += "↻"
                row(items, f"{stamp}   {kind}  {ev['folder']}/{ev['name']}")
        page.append(button(t("Refresh history", "Actualizează istoricul"), fill))
        page.append(items)
        fill()


def launch(history=False):
    app = Gtk.Application(application_id="org.omarchy.RcloneSettings", flags=Gio.ApplicationFlags.NON_UNIQUE)
    def activate(app):
        win = app.get_active_window() or Settings(app)
        win.present()
        if history:
            win.tabs.set_current_page(2)
    app.connect("activate", activate)
    app.run([])
