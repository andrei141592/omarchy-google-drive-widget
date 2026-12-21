"""Review local bisync siblings without discarding either version."""

import os
from pathlib import Path
import re
import shutil
import stat

import core as c

SUFFIX = re.compile(r"^(.+)\.conflict([12])(\.[^/]*)?$")
LIMIT = 20000


def fingerprint(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def scan(pairs):
    groups = []
    remaining = LIMIT
    for p in pairs:
        root = Path(p["folder"])

        def fail(exc):
            raise exc

        for parent, dirs, names in os.walk(root, onerror=fail):
            remaining -= len(dirs) + len(names)
            if remaining < 0:
                return dict(groups=groups, truncated=True)
            files = set(names)
            for name in sorted(names):
                match = SUFFIX.fullmatch(name)
                if not match or match[2] != "1":
                    continue
                suffix = match[3] or ""
                other = match[1] + ".conflict2" + suffix
                original = match[1] + suffix
                if other not in files or original in files or original in (".", ".."):
                    continue
                folder = Path(parent)
                paths = [folder / name, folder / other]
                try:
                    details = [path.lstat() for path in paths]
                except FileNotFoundError:
                    continue
                if not all(stat.S_ISREG(s.st_mode) for s in details):
                    continue
                groups.append(
                    dict(
                        pair=p["id"],
                        original=str((folder / original).relative_to(root)),
                        copies=[
                            dict(
                                name=path.name,
                                size=s.st_size,
                                mtime=s.st_mtime,
                                fingerprint=fingerprint(s),
                            )
                            for path, s in zip(paths, details)
                        ],
                    )
                )
                if len(groups) >= 100:
                    return dict(groups=groups, truncated=True)
    return dict(groups=groups, truncated=False)


def restore(group, choice, apply):
    """Accept only a group returned by scan. Never overwrite or remove either sibling."""
    with c.locked():
        pair = c.find(c.config(), group["pair"])
        relative = Path(group["original"])
        if relative.is_absolute() or ".." in relative.parts or choice not in (1, 2):
            raise ValueError("Invalid choice")
        flags = os.O_DIRECTORY | os.O_NOFOLLOW
        fd = os.open(pair["folder"], flags)
        try:
            for part in relative.parts[:-1]:
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd)
                fd = child
            for item in group["copies"]:
                name = item["name"]
                if (
                    Path(name).name != name
                    or fingerprint(os.stat(name, dir_fd=fd, follow_symlinks=False))
                    != item["fingerprint"]
                ):
                    raise ValueError("Conflict changed. Refresh first.")
            if relative.name in os.listdir(fd):
                raise ValueError("Original already exists")
            if not apply:
                return
            item = group["copies"][choice - 1]
            src = os.open(item["name"], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(src, "rb") as source:
                if fingerprint(os.fstat(src)) != item["fingerprint"]:
                    raise ValueError("Conflict changed. Refresh first.")
                # Stage in an excluded temporary file on the same filesystem.
                import secrets

                tmp = ".omarchy-" + secrets.token_hex(12) + ".tmp"
                out = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=fd)
                try:
                    with os.fdopen(out, "wb") as target:
                        shutil.copyfileobj(source, target)
                    if fingerprint(os.fstat(src)) != item["fingerprint"]:
                        raise ValueError("File changed during copy")
                    os.link(tmp, relative.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
                finally:
                    os.unlink(tmp, dir_fd=fd)
        finally:
            os.close(fd)
