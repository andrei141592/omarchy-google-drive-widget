"""Render settings without opening a desktop window. Run from tests/smoke."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path.home() / ".config/omarchy/plugins/community.rclone"))
import settings as ui
import core as c

ui.Gtk.init()
app = ui.Gtk.Application(flags=ui.Gio.ApplicationFlags.NON_UNIQUE)
app.register(None)
win = ui.Settings(app)
win.present()
assert win.tabs.get_n_pages() == 4
win.watch.set_active(True)
win.interval.set_selected(1)
win.limit.set_value(2048)
win.apply()
assert c.config()["minutes"] == 10 and c.config()["bandwidth"] == 2048
assert c.config()["watch"]
win.refresh()
win.destroy()
print("GTK settings test passed")
