"""One Linux inotify queue for all pairs. The timer remains the fallback."""

import ctypes
import fnmatch
import os
from pathlib import Path
import select
import struct
import subprocess as sp
import time

import core as c

CLOSE_WRITE, MOVED_FROM, MOVED_TO, CREATE, DELETE = 8, 64, 128, 256, 512
DELETE_SELF, MOVE_SELF, OVERFLOW, IGNORED = 1024, 2048, 16384, 32768
ONLYDIR, NOFOLLOW, ISDIR = 0x01000000, 0x02000000, 0x40000000
MASK = CLOSE_WRITE | MOVED_FROM | MOVED_TO | CREATE | DELETE | DELETE_SELF | MOVE_SELF
HEADER = struct.Struct("iIII")
QUIET, MAX_WAIT = 3, 25
lib = ctypes.CDLL(None, use_errno=True)
lib.inotify_add_watch.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32]


def deadline(first, last):
    return min(first + MAX_WAIT, last + QUIET)


def start(key):
    # Wait only for this unit. An edit during transfer stays in the kernel queue.
    sp.run(
        ["systemctl", "--user", "start", f"omarchy-rclone-folder@{key}.service"],
        stdout=sp.DEVNULL,
        stderr=sp.DEVNULL,
    )


def watch(cfg, trigger=start, ready=None):
    pending = {}
    rules = {}
    for pair in cfg["pairs"]:
        filters = c.folder(pair) / "exclusions"
        source = filters if filters.exists() else c.ROOT / "exclusions"
        rules[pair["id"]] = [
            s[2:] for s in source.read_text().splitlines() if s.startswith("- ")
        ] + cfg["exclude"]

    def ignored(key, name, directory):
        return any(
            fnmatch.fnmatchcase(name, pat.rstrip("/"))
            for pat in rules[key]
            if directory or not pat.endswith("/")
        )

    def add_tree(key, path):
        for root, dirs, _ in os.walk(path, followlinks=False):
            wd = lib.inotify_add_watch(fd, os.fsencode(root), MASK | ONLYDIR | NOFOLLOW)
            if wd < 0:
                if not os.path.isdir(root):
                    dirs.clear()
                    continue
                raise OSError(ctypes.get_errno(), "Cannot watch directory. Check inotify limits.")
            paths[wd] = (key, root)
            dirs[:] = [d for d in dirs if not ignored(key, d, True)]

    while True:
        paths = {}
        fd = lib.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
        if fd < 0:
            raise OSError(ctypes.get_errno(), "Cannot start inotify")
        try:
            for pair in cfg["pairs"]:
                add_tree(pair["id"], pair["folder"])
            if ready:
                ready()
            rebuild = False
            while not rebuild:
                now = time.monotonic()
                due = {key: deadline(*times) for key, times in pending.items()}
                for key, at in due.items():
                    if at <= now:
                        del pending[key]
                        if (
                            not c.paused(cfg)
                            and (c.folder(c.find(cfg, key)) / "pair.json").is_file()
                        ):
                            trigger(key)
                        break
                else:
                    timeout = max(0, min(due.values()) - now) if due else None
                    if not select.select([fd], [], [], timeout)[0]:
                        continue
                    data = os.read(fd, 65536)
                    pos = 0
                    now = time.monotonic()
                    while pos < len(data):
                        wd, mask, _, size = HEADER.unpack_from(data, pos)
                        pos += HEADER.size
                        name = os.fsdecode(data[pos : pos + size].split(b"\0", 1)[0])
                        pos += size
                        if mask & OVERFLOW:
                            rebuild = True
                            for key in rules:
                                pending[key] = (now, now)
                            continue
                        if mask & IGNORED or wd not in paths:
                            continue
                        key, root = paths[wd]
                        directory = bool(mask & ISDIR)
                        if ignored(key, name, directory):
                            continue
                        if mask & (MOVE_SELF | DELETE_SELF) or directory and mask & MOVED_FROM:
                            rebuild = True
                        if directory and mask & (CREATE | MOVED_TO):
                            add_tree(key, os.path.join(root, name))
                        if not directory and mask == CREATE:
                            continue
                        first = pending.get(key, (now, now))[0]
                        pending[key] = (first, now)
        finally:
            os.close(fd)


if __name__ == "__main__":
    config = c.config()
    if config["watch"] and config["pairs"]:
        watch(config)
