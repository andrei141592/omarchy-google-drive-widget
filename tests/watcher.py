"""Exercise the path from an actual local edit through the watcher to real bisync."""

from pathlib import Path
import signal
import sys

home = Path.home()
assert (home / "bin/rclone").exists()
sys.path.insert(0, str(home / ".config/omarchy/plugins/community.rclone"))
import core as c
import watch


class Finished(Exception):
    pass


def ready():
    (home / "My Notes/ignore.tmp").touch()
    for i in range(10):
        (home / "My Notes/watch-test").write_text(str(i))


def trigger(key):
    assert key == "main"
    c.sync("sync", key)
    raise Finished()


assert watch.deadline(0, 24) == 25
signal.alarm(20)
try:
    watch.watch(c.config(), trigger, ready)
except Finished:
    pass
finally:
    signal.alarm(0)
assert (home / "cloud/Test/watch-test").read_text() == "9"
assert not (home / "cloud/Test/ignore.tmp").exists()
print("Watcher transfer passed")
