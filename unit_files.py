"""Receipts for the fixed set of user units installed by this checkout."""

import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

HOME = Path.home()
ROOT = Path(__file__).resolve().parent
PLUGIN = HOME / ".config/omarchy/plugins/community.rclone"
UNITS = HOME / ".config/systemd/user"
FILES = tuple(UNITS / ("omarchy-rclone" + suffix) for suffix in (
    ".service", ".timer", "-watch.service", "-folder@.service"
))
DROP = UNITS / "omarchy-rclone.timer.d/schedule.conf"
RECEIPT = HOME / ".local/state/omarchy-rclone/units.json"


def require(condition, path):
    if not condition:
        raise ValueError(f"Cannot verify ownership; inspect {path} before continuing.")


def regular(path):
    require(path.resolve() == path and not path.is_symlink() and path.is_file(), path)
    stat = path.stat()
    require(stat.st_nlink == 1 and stat.st_uid == os.getuid(), path)
    return stat


def fingerprint(path):
    stat = regular(path)
    return [stat.st_dev, stat.st_ino, stat.st_ctime_ns, hashlib.sha256(path.read_bytes()).hexdigest()]


def identity(path):
    stat = path.stat()
    return [str(path), stat.st_dev, stat.st_ino]


def record(data):
    with tempfile.NamedTemporaryFile("w", dir=RECEIPT.parent, delete=False) as out:
        json.dump(data, out)
    os.replace(out.name, RECEIPT)


def verify(*, installer=False):
    regular(RECEIPT)
    data = json.loads(RECEIPT.read_text())
    require(data["plugin"] == identity(PLUGIN) and PLUGIN.resolve() == PLUGIN, PLUGIN)
    require(data["checkout" if installer else "plugin"] == identity(ROOT), ROOT)
    for path in FILES:
        require(data.get(path.name) == fingerprint(path), path)
    # A higher-priority unit can shadow a perfectly intact installed file.
    for path in FILES:
        if "@" in path.name:
            continue  # Template, never addressed by systemctl here.
        fragment = sp.check_output(
            ["systemctl", "--user", "show", path.name, "-p", "FragmentPath", "--value"],
            text=True, timeout=15,
        ).rstrip("\n")
        require(fragment == str(path), path)
    return data


def preflight():
    for directory in (PLUGIN, UNITS, DROP.parent, RECEIPT.parent):
        require(directory.resolve() == directory, directory)
        require(not os.path.lexists(directory) or directory.is_dir(), directory)
    for path in FILES:
        source = ROOT / "systemd" / path.name
        require(source.is_file() and source.resolve() == source, source)
    for path in (*FILES, DROP, RECEIPT):
        require(path.resolve() == path and not os.path.lexists(path), path)


def update_schedule(text):
    data = verify()
    require(data.get(DROP.name) == fingerprint(DROP), DROP)
    with tempfile.NamedTemporaryFile("w", dir=DROP.parent, delete=False) as out:
        out.write(text)
    try:
        require(data[DROP.name] == fingerprint(DROP), DROP)
        os.replace(out.name, DROP)
    finally:
        Path(out.name).unlink(missing_ok=True)
    data[DROP.name] = fingerprint(DROP)
    record(data)


def create():
    preflight()
    from core import config, schedule_text

    text = schedule_text(config())
    data = {"checkout": identity(ROOT), "plugin": identity(PLUGIN)}
    UNITS.mkdir(parents=True, exist_ok=True)
    for path in FILES:
        with path.open("xb") as out:
            out.write((ROOT / "systemd" / path.name).read_bytes())
        data[path.name] = fingerprint(path)
    DROP.parent.mkdir(exist_ok=True)
    with DROP.open("x") as out:
        out.write(text)
    data[DROP.name] = fingerprint(DROP)
    record(data)


def remove():
    data = verify(installer=True)
    try:
        require(data.get(DROP.name) == fingerprint(DROP), DROP)
    except (ValueError, OSError):
        print(f"Leaving missing or unverified override alone: {DROP}", file=sys.stderr)
    else:
        DROP.unlink()
    for path in FILES:
        path.unlink()
    RECEIPT.unlink()


if __name__ == "__main__":
    try:
        actions = {
            "check": preflight,
            "create": create,
            "verify": lambda: verify(installer=True),
            "remove": remove,
        }
        actions[sys.argv[1]]()
    except (OSError, ValueError, KeyError, TypeError, sp.SubprocessError) as exc:
        sys.exit(str(exc))
