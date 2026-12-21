"""Integration checks with a real local rclone alias and temporary user state."""
import sys
from pathlib import Path
import subprocess as sp
import os

assert Path.home().joinpath("bin/rclone").exists()
sys.path.insert(0, str(Path.home() / ".config/omarchy/plugins/community.rclone"))
import core as c

cfg = c.config()
local = c.HOME / "Other data"
local.mkdir()
(local / "two").write_text("ok")
cloud = c.HOME / "cloud" / "Other"
def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("Unexpected success")

reject(c.add, local, "fixture", "Test/sub")
reject(c.add, local, "fixture", "../Other")
reject(c.add, local, "fixture", "Test")
key = c.add(local, "fixture", "Other")
reject(c.add, local, "fixture", "Third")
c.sync("sync", key)
assert (cloud / "two").read_text() == "ok"
c.pause("15")
assert c.paused(c.config())
assert "OnCalendar=" in c.DROP.read_text()
(local / "three").write_text("3")
c.sync("scheduled")
assert not (cloud / "three").exists()
c.pause("-1")
reject(c.sync, "sync", key)
c.pause("tomorrow")
assert c.config()["pause"] > c.now()
c.pause("60")
assert c.config()["pause"] - c.now() in (3599, 3600)
c.pause("0")
for mins in c.INTERVALS:
    c.save(dict(c.config(), minutes=mins))
    if os.environ.get("XDG_RUNTIME_DIR"):
        sp.run(["systemd-analyze", "calendar", c.DROP.read_text().split("OnCalendar=")[-1].splitlines()[0]], check=True, stdout=sp.DEVNULL)
c.save(dict(c.config(), minutes=15, bandwidth=1024, exclude=["*.temp"], notifications=False))
reject(c.save, dict(c.config(), exclude=["*"]))
(local / "excluded.temp").write_text("hidden")
(c.HOME / "My Notes" / "notyet").touch()
c.sync("sync", key)
assert not (cloud / "excluded.temp").exists()
assert not (c.HOME / "cloud/Test/notyet").exists()
assert (cloud / "three").exists()
(cloud / "remote").write_text("remote")
c.sync("sync", key)
events = c.read(c.STATE / "events.json")
assert any(e["kind"] == "up" and e["name"] == "three" for e in events), events
assert any(e["kind"] == "down" and e["name"] == "remote" for e in events), events
for i in range(15):
    (local / f"note{i}").write_text("baseline")
c.sync("sync", key)
(local / "note0").unlink()
(local / "note1").write_text("changed")
(cloud / "note1").write_text("also changed")
(local / "note2").write_text("change")
c.sync("sync", key)
events = c.read(c.STATE / "events.json")
assert any(e["kind"] == "delete" and e["name"] == "note0" for e in events), events
assert any(e["kind"] == "conflict" and "note1" in e["name"] for e in events), events
assert any(e["updated"] and e["name"] == "note2" for e in events), events
assert not (cloud / "note0").exists()
c.remove(key)
assert (local / "three").exists() and (cloud / "three").exists()
c.reconnect(key)
c.sync("sync", key)
assert len(c.read(c.STATE / "overview.json")["rows"]) == 2
c.remove(key)
print("Folder management, activity, schedule and pause tests passed")
