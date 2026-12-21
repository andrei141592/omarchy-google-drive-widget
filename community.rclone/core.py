"""Private state, scheduling and rclone operations for the Omarchy Drive widget."""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import sys
import tempfile
import time
from collections import deque
from contextlib import contextmanager

HOME = Path.home()
ROOT = Path(__file__).resolve().parent
STATE = HOME / ".local/state/omarchy-rclone"
CONFIG = HOME / ".config/omarchy-rclone.json"
UNIT = "omarchy-rclone"
DROP = HOME / ".config/systemd/user/omarchy-rclone.timer.d/schedule.conf"
INTERVALS = (5, 10, 15, 20, 30, 60, 120, 240, 360, 720, 1440)
DEFAULTS = dict(minutes=15, pause=0, notifications=True, bandwidth=0, warn=90, exclude=[])
os.environ["PATH"] = f"{HOME}/.local/bin:" + os.environ["PATH"]
os.umask(0o077)
STATE.mkdir(parents=True, exist_ok=True)


def now():
    return int(time.time())


def read(path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
    os.replace(f.name, path)


@contextmanager
def locked(wait=False):
    with (STATE / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            raise ValueError("A sync is running. Please retry after it finishes.") from None
        yield


def run(*cmd):
    return sp.check_output(cmd, text=True, timeout=60, env=dict(os.environ, LC_ALL="C"))


def remotes():
    return [s.split()[0][:-1] for s in run("rclone", "listremotes", "--long").splitlines()
            if re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*:\s+drive", s.strip())]


def validate(pairs):
    seen = set()
    for i, p in enumerate(pairs):
        local = Path(p["folder"])
        if not re.fullmatch(r"main|[a-f0-9]{12}", p["id"]) or p["id"] in seen:
            raise ValueError("Invalid or duplicate folder ID")
        seen.add(p["id"])
        if HOME not in local.parents or local.resolve() != local or local.relative_to(HOME).parts[0].startswith("."):
            raise ValueError("Select a dedicated folder under your home directory")
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", p["remote"]):
            raise ValueError("Invalid remote name")
        path = p["destination"]
        if any(not re.fullmatch(r"[\w-][\w .-]*", x) or x.endswith(" ") for x in path.split("/")):
            raise ValueError("Use a relative Drive folder such as Laptop/Documents")
        for other in pairs:
            if other["remote"] != p["remote"] or "version_path" not in other:
                continue
            archive = Path(other["version_path"].casefold())
            if Path(path.casefold()).is_relative_to(archive) or archive.is_relative_to(path.casefold()):
                raise ValueError("A Drive folder overlaps a version archive")
        for q in pairs[:i]:
            remote_a = Path(path.casefold())
            remote_b = Path(q["destination"].casefold())
            if (local.is_relative_to(q["folder"]) or Path(q["folder"]).is_relative_to(local)
                    or (p["remote"] == q["remote"] and
                        (remote_a.is_relative_to(remote_b) or remote_b.is_relative_to(remote_a)))):
                raise ValueError("Overlapping local or Drive folders are not allowed")


def config():
    cfg = read(CONFIG)
    if "pairs" not in cfg:
        cfg = {"pairs": [dict(cfg, id="main")]}
    validate(cfg["pairs"])
    return {**DEFAULTS, **cfg}


def folder(p):
    return STATE if p["id"] == "main" else STATE / "pairs" / p["id"]


def target(p):
    return p["remote"] + ":" + p["destination"]


def paused(cfg):
    return cfg["pause"] == -1 or cfg["pause"] > now()


def snapshot(cfg):
    rows = []
    for p in cfg["pairs"]:
        meta = read(folder(p) / "result.json", {})
        rows.append(dict(id=p["id"], name=str(Path(p["folder"]).relative_to(HOME)),
                         remote=p["remote"], dest=p["destination"], **meta))
    write(STATE / "overview.json", dict(rows=rows, minutes=cfg["minutes"], warn=cfg["warn"],
                                        pause=cfg["pause"], activity=read(STATE / "events.json", [])))


def notify(cfg, msg):
    if cfg["notifications"] and shutil.which("notify-send"):
        sp.Popen(["notify-send", "Google Drive", msg], stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def schedule(cfg):
    minutes = cfg["minutes"]
    if minutes not in INTERVALS:
        raise ValueError("Unsupported interval")
    calendar = f"*:00/{minutes}:00" if minutes < 60 else f"00/{minutes//60}:00:00"
    if minutes == 1440:
        calendar = "00:00:00"
    text = "[Timer]\nOnCalendar=\nOnCalendar=*-*-* " + calendar + "\nAccuracySec=5s\n"
    if cfg["pause"] > now():
        text += "OnCalendar=" + dt.datetime.fromtimestamp(cfg["pause"]).strftime("%Y-%m-%d %H:%M:%S") + "\n"
    DROP.parent.mkdir(parents=True, exist_ok=True)
    DROP.write_text(text)
    run("systemctl", "--user", "daemon-reload")
    if sp.run(["systemctl", "--user", "is-enabled", "--quiet", UNIT + ".timer"]).returncode == 0:
        run("systemctl", "--user", "restart", UNIT + ".timer")


def save(cfg):
    validate(cfg["pairs"])
    if any(not re.fullmatch(r"(?:\*\.)?[\w-][\w. -]*/?", x) for x in cfg["exclude"]):
        raise ValueError("Use simple exclusions such as *.tmp or cache/")
    old = config()
    write(CONFIG, cfg)
    try:
        if (old["minutes"], old["pause"]) != (cfg["minutes"], cfg["pause"]):
            schedule(cfg)
    except Exception:
        write(CONFIG, old)
        schedule(old)
        raise
    snapshot(cfg)
    if old["pairs"] != cfg["pairs"]:
        status = "empty" if not cfg["pairs"] else "ok"
        if any(read(folder(p)/"result.json", {}).get("error") for p in cfg["pairs"]):
            status = "failed"
        (STATE / "widget-status").write_text(status)


def pause(value):
    with locked():
        cfg = config()
        if value == "tomorrow":
            tomorrow = dt.date.today() + dt.timedelta(days=1)
            until = int(dt.datetime.combine(tomorrow, dt.time()).timestamp())
        elif value in ("15", "60"):
            until = now() + int(value) * 60
        elif value in ("0", "-1"):
            until = int(value)
        else:
            raise ValueError("Invalid pause duration")
        save(dict(cfg, pause=until))


def add(local, remote, destination):
    with locked():
        cfg = config()
        p = dict(new=True, id=secrets.token_hex(6), folder=str(Path(local).resolve(strict=True)),
                 remote=remote, destination=destination)
        validate(cfg["pairs"] + [p])
        if (Path(local) / ".omarchy-rclone-check").exists():
            raise ValueError("This folder already has a sync marker. Reconnect its existing pair.")
        if not Path(local).is_dir() or remote not in remotes():
            raise ValueError("Choose a local directory and a configured Drive remote")
        cfg["pairs"].append(p)
        save(cfg)
        return p["id"]


def remove(key):
    with locked():
        cfg = config()
        p = find(cfg, key)
        if (folder(p) / "pair.json").exists():
            cfg.setdefault("detached", []).append(p)
        cfg["pairs"].remove(p)
        save(cfg)


def reconnect(key):
    with locked():
        cfg = config()
        p = next(p for p in cfg["detached"] if p["id"] == key)
        cfg["pairs"].append(p)
        cfg["detached"].remove(p)
        save(cfg)


def find(cfg, key):
    return next(p for p in cfg["pairs"] if p["id"] == key)


def open_drive():
    folder_id = config().get("drive_folder_id", "")
    if folder_id and not re.fullmatch(r"[a-zA-Z0-9_-]+", folder_id):
        raise ValueError("Invalid Drive folder ID")
    suffix = "folders/" + folder_id if folder_id else "my-drive"
    sp.Popen(["xdg-open", "https://drive.google.com/drive/" + suffix],
             stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def open_path(key, web):
    p = find(config(), key)
    url = p["folder"]
    if web:
        parent, _, name = p["destination"].rpartition("/")
        listing = json.loads(run("rclone", "lsjson", p["remote"] + ":" + parent, "--dirs-only"))
        ids = [r["ID"] for r in listing if r["Name"] == name]
        if len(ids) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]+", ids[0]):
            raise ValueError("Drive folder missing or ambiguous")
        url = "https://drive.google.com/drive/folders/" + ids[0]
    sp.Popen(["xdg-open", url], stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def record(log, events, p, direction):
    msg, name = log.get("msg", ""), log.get("object", "")
    match = re.search(r"(?:Do queued copies to|Resync is copying files to)\s+- Path([12])", msg)
    if match:
        direction = "down" if match[1] == "1" else "up"
    kind = None
    if msg.startswith("Copied"):
        kind = direction
    elif msg.startswith("Deleted") or msg.startswith("Moved into backup dir"):
        kind = "delete"
    elif "New or changed in both paths" in msg or ("conflict" in msg.lower() and log.get("level") in ("warning", "error")):
        kind = "conflict"
        name = name or msg.split(" - ", 1)[-1][:120]
    if kind and name and name != p.get("marker", ".omarchy-rclone-check"):
        events.appendleft(dict(at=now(), folder=Path(p["folder"]).name, name=name[:200],
                               kind=kind, updated="replaced" in msg))
    return direction


def transfer(args, p):
    events = deque(read(STATE / "events.json", []), maxlen=100)
    direction = "change"
    errors = deque(maxlen=3)
    moved = set()
    with sp.Popen(args + ["--use-json-log", "--color", "NEVER", "-v"],
                  stdout=sp.PIPE, stderr=sp.STDOUT, text=True, errors="replace") as proc:
        for line in proc.stdout:
            try:
                entry = json.loads(line)
            except ValueError:
                errors.append(line.strip()[:160])
                continue
            if entry.get("msg") == "Moved (server-side)" and entry.get("object"):
                moved.add(entry["object"])
            if entry.get("msg") == "Copied (new)" and entry.get("object") in moved:
                entry["msg"] = "Copied (replaced existing)"
            direction = record(entry, events, p, direction)
            if entry.get("level") in ("error", "fatal", "critical"):
                errors.append(entry.get("msg", "")[:180])
    write(STATE / "events.json", list(events))
    if proc.returncode:
        raise RuntimeError(" · ".join(errors) or f"rclone exited with {proc.returncode}")


def sync_pair(cfg, p, initial):
    base = folder(p)
    local = Path(p["folder"])
    dest = target(p)
    marker = p.get("marker", ".omarchy-rclone-check")
    if not re.fullmatch(r"\.[\w.-]+", marker) or not local.is_dir():
        raise ValueError("Missing folder or invalid marker")
    pair = [str(local), dest]
    db, filters, identity = base / "bisync", base / "exclusions", base / "pair.json"
    base.mkdir(parents=True, exist_ok=True)
    if initial:
        if identity.exists() or db.exists() or (local / marker).exists():
            raise ValueError("Pair already initialized or incomplete. Inspect state before retrying.")
        if p["remote"] not in remotes():
            raise ValueError("Configure a Google Drive remote first")
        run("rclone", "mkdir", dest)
        if run("rclone", "lsf", dest):
            raise ValueError("Choose an empty Drive folder")
        shutil.copyfile(ROOT / "exclusions", filters)
        with (local / marker).open("x") as f:
            f.write(secrets.token_hex(16))
        run("rclone", "copyto", local / marker, dest + "/" + marker, "--immutable")
    else:
        if read(identity) != pair or not db.is_dir():
            raise ValueError("Pair changed or missing bisync state")
        if not filters.is_file():
            raise ValueError("Filter file missing")
        if not (local / marker).is_file() or (local / marker).is_symlink():
            raise ValueError("Missing or invalid local sync marker")
        run("rclone", "check", "--one-way", "--include", "/" + marker, str(local), dest)
    stamp = str(time.time_ns())
    version_path = p.get("version_path", ".omarchy-rclone-versions/" + p["id"])
    if any(not re.fullmatch(r"[\w. -]+", x) or x in (".", "..") for x in version_path.split("/")):
        raise ValueError("Invalid archive folder")
    args = ["rclone", "bisync", str(local), dest, "--workdir", db, "--filters-file", filters,
            "--check-access", "--check-filename", marker,
            "--max-delete", "10", "--resilient", "--recover", "--drive-skip-gdocs",
            "--drive-skip-shortcuts", "--backup-dir1", base / "versions" / stamp,
            "--backup-dir2", p["remote"] + ":" + version_path + "/" + stamp]
    if initial:
        args.append("--resync")
    if cfg["bandwidth"]:
        args.extend(["--bwlimit", str(int(cfg["bandwidth"])) + "K"])
    for pattern in cfg["exclude"]:
        if not re.fullmatch(r"(?:\*\.)?[\w-][\w. -]*/?", pattern):
            raise ValueError("Use simple exclusions such as *.tmp or cache/")
        args.extend(["--exclude", pattern])
    transfer(args, p)
    if initial:
        write(identity, pair)


def sync(action, key=None):
    with locked(wait=True):
        cfg = config()
        if paused(cfg):
            if action == "scheduled":
                return
            raise ValueError("Resume synchronization before syncing")
        rows = [find(cfg, key)] if key else cfg["pairs"]
        if not rows:
            snapshot(cfg)
            (STATE / "widget-status").write_text("empty")
            return
        status = STATE / "widget-status"
        status.write_text("running")
        failed = False
        for p in rows:
            base = folder(p)
            result = base / "result.json"
            last = read(result, {}).get("last", 0)
            write(result, dict(last=last, running=True))
            snapshot(cfg)
            try:
                init = action == "init" or (p.get("new") and not (base / "pair.json").exists())
                sync_pair(cfg, p, init)
                write(result, dict(last=now()))
            except Exception as exc:
                failed = True
                write(result, dict(last=last, error=str(exc)[:280]))
                print(f"Sync failed for {p['folder']}: {exc}", file=sys.stderr)
                notify(cfg, "Sync failed for " + Path(p["folder"]).name)
            snapshot(cfg)
        results = [read(folder(p) / "result.json", {}) for p in cfg["pairs"]]
        if not key and not failed:
            (STATE / "widget-success").write_text(str(now()))
        status.write_text("failed" if any(r.get("error") for r in results) else "ok")
        if failed:
            raise SystemExit(1)
    if action == "scheduled" and cfg["notifications"] and cfg["warn"]:
        for remote in set(p["remote"] for p in rows):
            checked = STATE / ("quota-" + remote)
            if not checked.exists() or now()-checked.stat().st_mtime >= 86400:
                try:
                    quota(remote, display=False)
                    checked.touch()
                except (sp.SubprocessError, ValueError):
                    print("Storage check unavailable", file=sys.stderr)


def quota(remote, display=True):
    cfg = config()
    if not any(p["remote"] == remote for p in cfg["pairs"]):
        raise ValueError("Unknown remote")
    info = json.loads(run("rclone", "about", remote + ":", "--json"))
    total, free = info.get("total", 0), info.get("free", -1)
    if total > 0 and free >= 0 and cfg["warn"] and (total-free)*100 >= total*cfg["warn"]:
        alarm = STATE / ("alert-" + remote)
        if not alarm.exists() or now()-alarm.stat().st_mtime > 86400:
            notify(cfg, f"Low Drive storage on {remote} ({100*free/total:.1f}% free)")
            alarm.touch()
    if display:
        print(json.dumps(dict(remote=remote, total=total, free=free)))
