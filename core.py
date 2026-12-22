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

import unit_files

HOME = Path.home()
ROOT = Path(__file__).resolve().parent
STATE = HOME / ".local/state/omarchy-rclone"
CONFIG = HOME / ".config/omarchy-rclone.json"
UNIT = "omarchy-rclone"
DROP = unit_files.DROP
INTERVALS = (5, 10, 15, 20, 30, 60, 120, 240, 360, 720, 1440)
DEFAULTS = dict(
    minutes=15, pause=0, watch=False, notifications=True, bandwidth=0, warn=90, exclude=[]
)
os.environ["PATH"] = f"{HOME}/.local/bin:" + os.environ["PATH"]
os.umask(0o077)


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
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            raise ValueError("A sync is running. Please retry after it finishes.") from None
        yield


def run(*cmd):
    return sp.check_output(cmd, text=True, timeout=60, env=dict(os.environ, LC_ALL="C"))


def remotes():
    return [
        s.split()[0][:-1]
        for s in run("rclone", "listremotes", "--long").splitlines()
        if re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*:\s+drive", s.strip())
    ]


def validate(pairs):
    seen = set()
    for i, p in enumerate(pairs):
        local = Path(p["folder"])
        if not re.fullmatch(r"main|[a-f0-9]{12}", p["id"]) or p["id"] in seen:
            raise ValueError("Invalid or duplicate folder ID")
        seen.add(p["id"])
        if (
            HOME not in local.parents
            or local.resolve() != local
            or local.relative_to(HOME).parts[0].startswith(".")
        ):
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
            if Path(path.casefold()).is_relative_to(archive) or archive.is_relative_to(
                path.casefold()
            ):
                raise ValueError("A Drive folder overlaps a version archive")
        for q in pairs[:i]:
            remote_a = Path(path.casefold())
            remote_b = Path(q["destination"].casefold())
            if (
                local.is_relative_to(q["folder"])
                or Path(q["folder"]).is_relative_to(local)
                or (
                    p["remote"] == q["remote"]
                    and (remote_a.is_relative_to(remote_b) or remote_b.is_relative_to(remote_a))
                )
            ):
                raise ValueError("Overlapping local or Drive folders are not allowed")


def validate_cfg(cfg):
    if set(cfg) - (set(DEFAULTS) | {"pairs", "detached", "drive_folder_id"}):
        raise ValueError("Unknown configuration key")
    if "drive_folder_id" in cfg and not re.fullmatch(r"[a-zA-Z0-9_-]+", cfg["drive_folder_id"]):
        raise ValueError("Invalid Drive folder ID")
    if not isinstance(cfg["pairs"], list) or not isinstance(cfg.get("detached", []), list):
        raise ValueError("Invalid pair list")
    validate(cfg["pairs"])
    if type(cfg["minutes"]) is not int or cfg["minutes"] not in INTERVALS:
        raise ValueError("Unsupported interval")
    for key, low, high in (
        ("pause", -1, 253402300799),
        ("bandwidth", 0, 1048576),
        ("warn", 0, 100),
    ):
        if type(cfg[key]) is not int or not low <= cfg[key] <= high:
            raise ValueError("Invalid numeric preference")
    if type(cfg["watch"]) is not bool:
        raise ValueError("Invalid watch setting")
    if type(cfg["notifications"]) is not bool:
        raise ValueError("Invalid notifications setting")
    if not isinstance(cfg["exclude"], list) or any(
        not re.fullmatch(r"(?:\*\.)?[\w-][\w. -]*/?", x) for x in cfg["exclude"]
    ):
        raise ValueError("Use simple exclusions such as *.tmp or cache/")
    seen = set()
    for pair in cfg["pairs"] + cfg.get("detached", []):
        if set(pair) - {"folder", "remote", "destination", "id", "marker", "version_path", "new"}:
            raise ValueError("Unknown folder key")
        if type(pair.get("new", False)) is not bool:
            raise ValueError("Invalid pair attribute")
        if pair["id"] in seen:
            raise ValueError("Duplicate folder ID")
        seen.add(pair["id"])
        if not re.fullmatch(r"\.[\w.-]+", pair.get("marker", ".omarchy-rclone-check")):
            raise ValueError("Invalid marker")
        if "version_path" in pair and any(
            not re.fullmatch(r"[\w. -]+", x) or x in (".", "..")
            for x in pair["version_path"].split("/")
        ):
            raise ValueError("Invalid version path")
    for pair in cfg.get("detached", []):
        validate([pair])


def config():
    cfg = read(CONFIG)
    if not isinstance(cfg, dict):
        raise ValueError("Missing or invalid configuration")
    if "pairs" not in cfg:
        cfg = {"pairs": [dict(cfg, id="main")]}
    cfg = {**DEFAULTS, **cfg}
    validate_cfg(cfg)
    return cfg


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
        rows.append(
            dict(
                id=p["id"],
                name=str(Path(p["folder"]).relative_to(HOME)),
                remote=p["remote"],
                dest=p["destination"],
                **meta,
            )
        )
    write(
        STATE / "overview.json",
        dict(
            rows=rows,
            minutes=cfg["minutes"],
            warn=cfg["warn"],
            pause=cfg["pause"],
            activity=read(STATE / "events.json", [])[:5],
        ),
    )


def notify(cfg, msg):
    if cfg["notifications"] and shutil.which("notify-send"):
        sp.Popen(["notify-send", "Google Drive", msg], stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def schedule_text(cfg):
    minutes = cfg["minutes"]
    if minutes not in INTERVALS:
        raise ValueError("Unsupported interval")
    calendar = f"*:00/{minutes}:00" if minutes < 60 else f"00/{minutes // 60}:00:00"
    if minutes == 1440:
        calendar = "00:00:00"
    text = "[Timer]\nOnCalendar=\nOnCalendar=*-*-* " + calendar + "\nAccuracySec=5s\n"
    if cfg["pause"] > now():
        text += (
            "OnCalendar="
            + dt.datetime.fromtimestamp(cfg["pause"]).strftime("%Y-%m-%d %H:%M:%S")
            + "\n"
        )
    return text


def schedule(cfg):
    unit_files.update_schedule(schedule_text(cfg))
    run("systemctl", "--user", "daemon-reload")
    if sp.run(["systemctl", "--user", "is-enabled", "--quiet", UNIT + ".timer"]).returncode == 0:
        run("systemctl", "--user", "restart", UNIT + ".timer")


def configure_watch(cfg):
    unit_files.verify()
    unit = UNIT + "-watch.service"
    if cfg["watch"]:
        run("systemctl", "--user", "enable", unit)
        run("systemctl", "--user", "restart", unit)
    else:
        run("systemctl", "--user", "disable", "--now", unit)


def save(cfg):
    validate_cfg(cfg)
    old = config()
    reload_watch = (
        old["watch"] != cfg["watch"]
        or cfg["watch"]
        and any(cfg[k] != old[k] for k in ("pairs", "pause", "exclude"))
    )
    write(CONFIG, cfg)
    try:
        if (old["minutes"], old["pause"]) != (cfg["minutes"], cfg["pause"]):
            schedule(cfg)
        if reload_watch:
            configure_watch(cfg)
    except Exception:
        write(CONFIG, old)
        schedule(old)
        if reload_watch:
            configure_watch(old)
        raise
    snapshot(cfg)
    if old["pairs"] != cfg["pairs"]:
        status = "empty" if not cfg["pairs"] else "ok"
        if any(read(folder(p) / "result.json", {}).get("error") for p in cfg["pairs"]):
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


def add(local, remote, destination, preview=False):
    with locked():
        cfg = config()
        p = dict(
            new=True,
            id=secrets.token_hex(6),
            folder=str(Path(local).resolve(strict=True)),
            remote=remote,
            destination=destination,
        )
        validate(cfg["pairs"] + [p])
        if (Path(local) / ".omarchy-rclone-check").exists():
            raise ValueError("This folder already has a sync marker. Reconnect its existing pair.")
        if not Path(local).is_dir() or remote not in remotes():
            raise ValueError("Choose a local directory and a configured Drive remote")
        if preview:
            return dict(local=p["folder"], target=target(p), requires_empty_destination=True)
        cfg["pairs"].append(p)
        save(cfg)
        return p["id"]


def remove(key, preview=False):
    with locked():
        cfg = config()
        p = find(cfg, key)
        if (folder(p) / "pair.json").exists():
            cfg.setdefault("detached", []).append(p)
        cfg["pairs"].remove(p)
        if not preview:
            save(cfg)


def reconnect(key, preview=False):
    with locked():
        cfg = config()
        p = next(p for p in cfg["detached"] if p["id"] == key)
        cfg["pairs"].append(p)
        cfg["detached"].remove(p)
        validate_cfg(cfg)
        if not preview:
            save(cfg)


def find(cfg, key):
    return next(p for p in cfg["pairs"] if p["id"] == key)


def open_drive():
    folder_id = config().get("drive_folder_id", "")
    if folder_id and not re.fullmatch(r"[a-zA-Z0-9_-]+", folder_id):
        raise ValueError("Invalid Drive folder ID")
    suffix = "folders/" + folder_id if folder_id else "my-drive"
    sp.Popen(
        ["xdg-open", "https://drive.google.com/drive/" + suffix],
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    )


def drive_folders(remote, parent=""):
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", remote):
        raise ValueError("Invalid connection")
    if parent and any(not re.fullmatch(r"[\w-][\w .-]*", x) for x in parent.split("/")):
        raise ValueError("Invalid parent")
    cmd = [
        "rclone",
        "lsjson",
        remote + ":" + parent,
        "--dirs-only",
        "--no-modtime",
        "--drive-skip-shortcuts",
    ]
    # Bound memory even for very crowded remote folders.
    import selectors

    data = bytearray()
    until = time.monotonic() + 60
    with sp.Popen(cmd, stdout=sp.PIPE) as proc, selectors.DefaultSelector() as selector:
        selector.register(proc.stdout, selectors.EVENT_READ)
        try:
            while True:
                if not selector.select(max(0, until - time.monotonic())):
                    raise sp.TimeoutExpired(cmd, 60)
                chunk = os.read(proc.stdout.fileno(), 65536)
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > 8 * 1024 * 1024:
                    raise ValueError("Drive folder listing exceeds 8 MiB")
            if proc.wait(timeout=max(0, until - time.monotonic())):
                raise sp.CalledProcessError(proc.returncode, cmd)
        finally:
            if proc.poll() is None:
                proc.kill()
    items = json.loads(data)
    if not isinstance(items, list) or len(items) > 5000:
        raise ValueError("Drive folder listing exceeds 5000 entries")
    return items


def list_parent(key):
    items = drive_folders(*key)
    return time.monotonic(), items


def drive_id(p, cache=None):
    parent, _, name = p["destination"].rpartition("/")
    key = (p["remote"], parent)
    cache = {} if cache is None else cache
    if key not in cache or time.monotonic() - cache[key][0] > 10:
        cache[key] = list_parent(key)
    ids = [r.get("ID") for r in cache[key][1] if r.get("Name") == name and r.get("IsDir")]
    if len(ids) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]{1,256}", ids[0] or ""):
        raise ValueError("Drive folder missing or ambiguous")
    path = folder(p) / "drive-id.json"
    if path.exists() and read(path) != ids[0]:
        raise ValueError("Drive folder ID changed. Check for a renamed or replaced folder.")
    return ids[0]


def open_path(key, web):
    p = find(config(), key)
    url = p["folder"]
    if web:
        url = "https://drive.google.com/drive/folders/" + drive_id(p)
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
    elif "New or changed in both paths" in msg or (
        "conflict" in msg.lower() and log.get("level") in ("warning", "error")
    ):
        kind = "conflict"
        name = name or msg.split(" - ", 1)[-1][:120]
    if kind and name and name != p.get("marker", ".omarchy-rclone-check"):
        events.appendleft(
            dict(
                at=now(),
                pair=p["id"],
                folder=Path(p["folder"]).name,
                name=name[:200],
                kind=kind,
                updated="replaced" in msg,
            )
        )
    return direction


def progress(entry):
    stats = entry.get("stats")
    if not isinstance(stats, dict):
        return None
    total = stats.get("totalBytes", 0)
    done = stats.get("bytes", 0)
    if type(total) is int and type(done) is int and 0 <= done <= total and total > 0:
        return {"bytes": done, "total": total}


def transfer(args, p, cfg):
    events = deque(read(STATE / "events.json", []), maxlen=100)
    direction = "change"
    errors = deque(maxlen=3)
    moved = deque(maxlen=1024)
    last_update = 0
    with sp.Popen(
        args
        + [
            "--stats",
            "2s",
            "--stats-log-level",
            "NOTICE",
            "--use-json-log",
            "--color",
            "NEVER",
            "-v",
        ],
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        text=True,
        errors="replace",
    ) as proc:
        for line in proc.stdout:
            try:
                entry = json.loads(line)
            except ValueError:
                errors.append(line.strip()[:160])
                continue
            info = progress(entry)
            if info and time.monotonic() - last_update >= 2:
                path = folder(p) / "result.json"
                write(path, dict(read(path, {}), progress=info))
                snapshot(cfg)
                last_update = time.monotonic()
            if entry.get("msg") == "Moved (server-side)" and entry.get("object"):
                moved.append(entry["object"])
            if entry.get("msg") == "Copied (new)" and entry.get("object") in moved:
                entry["msg"] = "Copied (replaced existing)"
            direction = record(entry, events, p, direction)
            if entry.get("level") in ("error", "fatal", "critical"):
                errors.append(entry.get("msg", "")[:180])
    write(STATE / "events.json", list(events))
    if proc.returncode:
        raise RuntimeError(" · ".join(errors) or f"rclone exited with {proc.returncode}")


def filter_args(cfg):
    return [arg for pattern in cfg["exclude"] for arg in ("--exclude", pattern)]


def check_marker(p):
    marker = p.get("marker", ".omarchy-rclone-check")
    local = Path(p["folder"])
    tag = local / marker
    if not tag.is_file() or tag.is_symlink():
        raise ValueError("Missing or invalid local sync marker")
    before = tag.stat()
    cmd = ["rclone", "check", "--one-way", "--include", "/" + marker, str(local), target(p)]
    if sp.run(cmd, stdout=sp.DEVNULL, timeout=60).returncode:
        raise ValueError("Remote access marker missing or different")
    return time.monotonic(), before


def sync_pair(cfg, p, initial, preview=None, listings=None, pipeline=None):
    base = folder(p)
    local = Path(p["folder"])
    dest = target(p)
    marker = p.get("marker", ".omarchy-rclone-check")
    if not re.fullmatch(r"\.[\w.-]+", marker) or not local.is_dir():
        raise ValueError("Missing folder or invalid marker")
    pair = [str(local), dest]
    db, filters, identity = base / "bisync", base / "exclusions", base / "pair.json"
    if initial and preview is not None:
        raise ValueError("Initialize an empty destination first")
    if initial:
        base.mkdir(parents=True, exist_ok=True)
        if identity.exists() or db.exists() or (local / marker).exists():
            raise ValueError(
                "Pair already initialized or incomplete. Inspect state before retrying."
            )
        if p["remote"] not in remotes():
            raise ValueError("Configure a Google Drive remote first")
        run("rclone", "mkdir", dest)
        if run("rclone", "lsf", dest):
            raise ValueError("Choose an empty Drive folder")
        pinned = drive_id(p)
        if listings is not None:
            listings.clear()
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
        if pipeline:
            pipeline.request(p)
            pipeline.collect(p, listings)
        pinned = drive_id(p, listings)
        if pipeline:
            pipeline.verify(p)
        else:
            check_marker(p)
    if preview is not None:
        # Keep dry-run locks and reconstructed listings out of the active database.
        tmp = Path(preview)
        db = shutil.copytree(db, tmp / "bisync")
        for f in (filters, base / "exclusions.md5"):
            if f.exists():
                shutil.copyfile(f, tmp / f.name)
        filters = tmp / "exclusions"
    stamp = str(time.time_ns())
    version_path = p.get("version_path", ".omarchy-rclone-versions/" + p["id"])
    if any(not re.fullmatch(r"[\w. -]+", x) or x in (".", "..") for x in version_path.split("/")):
        raise ValueError("Invalid archive folder")
    args = [
        "rclone",
        "bisync",
        str(local),
        dest,
        "--workdir",
        db,
        "--filters-file",
        filters,
        "--check-access",
        "--check-filename",
        marker,
        "--max-delete",
        "10",
        "--resilient",
        "--recover",
        "--drive-skip-gdocs",
        "--drive-skip-shortcuts",
        "--backup-dir1",
        base / "versions" / stamp,
        "--backup-dir2",
        p["remote"] + ":" + version_path + "/" + stamp,
    ]
    if initial:
        args.append("--resync")
    if cfg["bandwidth"]:
        args.extend(["--bwlimit", str(int(cfg["bandwidth"])) + "K"])
    args.extend(filter_args(cfg))
    if preview is not None:
        return args + ["--dry-run", "--use-json-log", "--color", "NEVER", "-v"]
    pin = base / "drive-id.json"
    if not pin.exists():
        write(pin, pinned)
    if pipeline:
        pipeline.prefetch(listings)
    transfer(args, p, cfg)
    if initial:
        write(identity, pair)


def batch_markers(pairs):
    """Compare only marker files, using the same MD5 metadata as rclone check on Drive."""
    if len(pairs) == 1:
        return {pairs[0]["id"]: check_marker(pairs[0])}
    import hashlib

    names = {}
    local = {}
    for pair in pairs:
        marker = pair.get("marker", ".omarchy-rclone-check")
        tag = Path(pair["folder"]) / marker
        try:
            if not tag.is_file() or tag.is_symlink() or tag.stat().st_size > 4096:
                continue
            before = tag.stat()
            with tag.open("rb") as f:
                value = hashlib.md5(f.read(4097), usedforsecurity=False).hexdigest()
        except OSError:
            continue
        name = pair["destination"] + "/" + marker
        names[name] = pair["id"]
        local[name] = (value, before)
    if not names:
        return {}
    cmd = [
        "rclone",
        "hashsum",
        "MD5",
        pairs[0]["remote"] + ":",
        "--no-traverse",
        "--drive-skip-shortcuts",
        "--files-from-raw",
        "-",
    ]
    output = sp.check_output(cmd, input="".join(n + "\n" for n in names), text=True, timeout=60)
    verified = {}
    seen = set()
    for line in output.splitlines():
        value, _, name = line.partition("  ")
        if name in seen:
            return {}
        seen.add(name)
        if name in local and local[name][0] == value:
            verified[names[name]] = (time.monotonic(), local[name][1])
    return verified


class MarkerPipeline:
    """Group up to twelve read-only probes per connection. Never parallelize writes."""

    def __init__(self, rows):
        from concurrent.futures import ThreadPoolExecutor

        self.rows = rows
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = {}
        self.listing = {}
        self.next_index = 0

    def request(self, item):
        if item["id"] in self.pending:
            return
        batch = [item]
        for other in self.rows[self.next_index :]:
            if (
                other["remote"] == item["remote"]
                and other["id"] not in self.pending
                and other["id"] != item["id"]
                and (folder(other) / "pair.json").is_file()
            ):
                batch.append(other)
                if len(batch) == 12:
                    break
        future = self.pool.submit(batch_markers, batch)
        for pair in batch:
            self.pending[pair["id"]] = future

    def verify(self, p):
        future = self.pending.pop(p["id"])
        try:
            checked = future.result().get(p["id"])
        except (OSError, sp.SubprocessError):
            checked = None
        tag = Path(p["folder"]) / p.get("marker", ".omarchy-rclone-check")
        if checked:
            at, before = checked
            current = tag.lstat()
            if (
                time.monotonic() - at <= 10
                and current.st_ino == before.st_ino
                and current.st_dev == before.st_dev
                and current.st_ctime_ns == before.st_ctime_ns
                and not tag.is_symlink()
            ):
                return
        check_marker(p)

    def collect(self, p, listings):
        key = (p["remote"], p["destination"].rpartition("/")[0])
        future = self.listing.pop(key, None)
        if future:
            listings[key] = future.result()

    def prefetch(self, listings):
        if self.next_index < len(self.rows):
            item = self.rows[self.next_index]
            if (folder(item) / "pair.json").is_file():
                self.request(item)
                key = (item["remote"], item["destination"].rpartition("/")[0])
                if key not in listings and key not in self.listing:
                    self.listing[key] = self.pool.submit(list_parent, key)


def sync(action, key=None, wait=True):
    with locked(wait=wait):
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
        listings = {}
        pipeline = MarkerPipeline(rows)
        try:
            for i, p in enumerate(rows):
                pipeline.next_index = i + 1
                base = folder(p)
                result = base / "result.json"
                last = read(result, {}).get("last", 0)
                write(result, dict(last=last, running=True))
                snapshot(cfg)
                try:
                    init = action == "init" or (p.get("new") and not (base / "pair.json").exists())
                    sync_pair(cfg, p, init, listings=listings, pipeline=pipeline)
                    write(result, dict(last=now()))
                except Exception as exc:
                    failed = True
                    write(result, dict(last=last, error=str(exc)[:280]))
                    print(f"Sync failed for {p['folder']}: {exc}", file=sys.stderr)
                    notify(cfg, "Sync failed for " + Path(p["folder"]).name)
                snapshot(cfg)
        finally:
            pipeline.pool.shutdown()
        results = [read(folder(p) / "result.json", {}) for p in cfg["pairs"]]
        if not key and not failed:
            (STATE / "widget-success").write_text(str(now()))
        status.write_text("failed" if any(r.get("error") for r in results) else "ok")
        if failed:
            raise SystemExit(1)
    if action == "scheduled" and cfg["notifications"] and cfg["warn"]:
        for remote in set(p["remote"] for p in rows):
            checked = STATE / ("quota-" + remote)
            if not checked.exists() or now() - checked.stat().st_mtime >= 86400:
                try:
                    quota(remote, display=False, fresh=True)
                    checked.touch()
                except (sp.SubprocessError, ValueError):
                    print("Storage check unavailable", file=sys.stderr)


def quota(remote, display=True, fresh=False, alert=True):
    cfg = config()
    if not any(p["remote"] == remote for p in cfg["pairs"]):
        raise ValueError("Unknown remote")
    cache = STATE / ("storage-" + remote + ".json")
    info = read(cache, {})
    if fresh or not 0 <= now() - info.get("checked", 0) < 300:
        raw = json.loads(run("rclone", "about", remote + ":", "--json"))
        info = dict(
            remote=remote, total=raw.get("total", 0), free=raw.get("free", -1), checked=now()
        )
        write(cache, info)
    total, free = info["total"], info["free"]
    if (
        alert
        and total > 0
        and free >= 0
        and cfg["warn"]
        and (total - free) * 100 >= total * cfg["warn"]
    ):
        alarm = STATE / ("alert-" + remote)
        if not alarm.exists() or now() - alarm.stat().st_mtime > 86400:
            notify(cfg, f"Low Drive storage on {remote} ({100 * free / total:.1f}% free)")
            alarm.touch()
    if display:
        print(json.dumps(info))
    return info
